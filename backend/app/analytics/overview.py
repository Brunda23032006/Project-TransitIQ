"""Complaint analysis: the feedback frame, headline summaries and insight sentences.

load_feedback is the only place SQL becomes a DataFrame. Every other analytics
function accepts the frame it returns, so there is exactly one spot where the
derived columns (is_complaint, is_severe, time_slot) are attached.

The insight functions at the bottom turn computed numbers into readable
sentences. Nothing there invents a figure: every sentence is formatted from a
value the rest of the engine produced, and an insight is only emitted when
its underlying sample clears MIN_FEEDBACK_FOR_INSIGHT.
"""

from datetime import datetime, timedelta

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analytics import RATING_COLUMNS, safe_mean, safe_rate
from app.analytics.deterioration import (
    DEFAULT_COMPARISON_DAYS,
    TrendStatus,
    compare_periods,
    deteriorating_route_ids,
)
from app.analytics.time_analysis import slot_for_hour, worst_time_slot
from app.models import Feedback, Route
from app.models.feedback import (
    CATEGORY_LABELS,
    COMPLAINT_SEVERITIES,
    SEVERE_SEVERITIES,
    FeedbackCategory,
    Severity,
)

# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

# Declared up front so an empty result still has the right shape and every
# downstream groupby works instead of raising KeyError.
FEEDBACK_COLUMNS = [
    "id",
    "route_id",
    "route_number",
    "route_name",
    "trip_id",
    "bus_id",
    "overall_rating",
    "punctuality_rating",
    "cleanliness_rating",
    "crowding_rating",
    "driver_behavior_rating",
    "category",
    "severity",
    "comment",
    "classified_by",
    "data_source",
    "submitted_at",
]

DERIVED_COLUMNS = ["is_complaint", "is_severe", "hour", "time_slot", "time_slot_label", "date"]


def empty_feedback_frame() -> pd.DataFrame:
    frame = pd.DataFrame(columns=FEEDBACK_COLUMNS + DERIVED_COLUMNS)
    frame["submitted_at"] = pd.to_datetime(frame["submitted_at"])
    for column in RATING_COLUMNS:
        frame[column] = frame[column].astype("float64")
    frame["is_complaint"] = frame["is_complaint"].astype("bool")
    frame["is_severe"] = frame["is_severe"].astype("bool")
    return frame


def load_feedback(
    db: Session,
    route_id: int | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    category: FeedbackCategory | None = None,
    severity: Severity | None = None,
) -> pd.DataFrame:
    """Read feedback (joined to its route) into a DataFrame, filters applied in SQL."""
    stmt = (
        select(
            Feedback.id,
            Feedback.route_id,
            Route.route_number,
            Route.route_name,
            Feedback.trip_id,
            Feedback.bus_id,
            Feedback.overall_rating,
            Feedback.punctuality_rating,
            Feedback.cleanliness_rating,
            Feedback.crowding_rating,
            Feedback.driver_behavior_rating,
            Feedback.category,
            Feedback.severity,
            Feedback.comment,
            Feedback.classified_by,
            Feedback.data_source,
            Feedback.submitted_at,
        )
        .join(Route, Route.id == Feedback.route_id)
    )

    if route_id is not None:
        stmt = stmt.where(Feedback.route_id == route_id)
    if start_date is not None:
        stmt = stmt.where(Feedback.submitted_at >= start_date)
    if end_date is not None:
        stmt = stmt.where(Feedback.submitted_at <= end_date)
    if category is not None:
        stmt = stmt.where(Feedback.category == category)
    if severity is not None:
        stmt = stmt.where(Feedback.severity == severity)

    rows = db.execute(stmt).all()
    if not rows:
        return empty_feedback_frame()

    frame = pd.DataFrame(rows, columns=FEEDBACK_COLUMNS)
    return attach_derived_columns(frame)


def attach_derived_columns(frame: pd.DataFrame) -> pd.DataFrame:
    """Add the columns the analytics functions group by."""
    if frame.empty:
        return empty_feedback_frame()

    frame = frame.copy()
    # SQLAlchemy hands back enum members; store their plain string values so
    # groupby keys match the API's category/severity strings exactly.
    for column in ("category", "severity", "classified_by", "data_source"):
        frame[column] = frame[column].map(
            lambda value: value.value if hasattr(value, "value") else value
        )

    complaint_values = {member.value for member in COMPLAINT_SEVERITIES}
    severe_values = {member.value for member in SEVERE_SEVERITIES}
    frame["is_complaint"] = frame["severity"].isin(complaint_values)
    frame["is_severe"] = frame["severity"].isin(severe_values)

    frame["submitted_at"] = pd.to_datetime(frame["submitted_at"])
    frame["hour"] = frame["submitted_at"].dt.hour
    slots = frame["hour"].map(slot_for_hour)
    frame["time_slot"] = slots.map(lambda slot: slot.key)
    frame["time_slot_label"] = slots.map(lambda slot: slot.label)
    frame["date"] = frame["submitted_at"].dt.date

    for column in RATING_COLUMNS:
        frame[column] = frame[column].astype("float64")

    return frame


def load_route_lookup(db: Session, active_only: bool = False) -> dict[int, dict]:
    """route_id -> basic route fields, used to label analytics output."""
    stmt = select(Route.id, Route.route_number, Route.route_name, Route.active)
    if active_only:
        stmt = stmt.where(Route.active.is_(True))
    return {
        row.id: {
            "route_id": row.id,
            "route_number": row.route_number,
            "route_name": row.route_name,
            "active": row.active,
        }
        for row in db.execute(stmt).all()
    }


# ---------------------------------------------------------------------------
# Summaries
# ---------------------------------------------------------------------------


def rating_summary(frame: pd.DataFrame) -> dict:
    """Average of each of the five rating dimensions."""
    return {
        "feedback_count": int(len(frame)),
        "average_overall_rating": safe_mean(frame["overall_rating"]),
        "average_punctuality_rating": safe_mean(frame["punctuality_rating"]),
        "average_cleanliness_rating": safe_mean(frame["cleanliness_rating"]),
        "average_crowding_rating": safe_mean(frame["crowding_rating"]),
        "average_driver_behavior_rating": safe_mean(frame["driver_behavior_rating"]),
    }


def complaint_summary(frame: pd.DataFrame, now: datetime | None = None) -> dict:
    """Counts of feedback vs complaints, including month- and week-to-date.

    "This month" is the current calendar month to date.
    "This week" is the current ISO week, starting Monday.
    """
    now = now or datetime.now()
    total = int(len(frame))
    complaints = int(frame["is_complaint"].sum()) if total else 0
    severe = int(frame["is_severe"].sum()) if total else 0

    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    week_start = (now - timedelta(days=now.weekday())).replace(
        hour=0, minute=0, second=0, microsecond=0
    )

    if total:
        complaint_rows = frame[frame["is_complaint"]]
        this_month = int((complaint_rows["submitted_at"] >= month_start).sum())
        this_week = int((complaint_rows["submitted_at"] >= week_start).sum())
    else:
        this_month = 0
        this_week = 0

    return {
        "total_feedback": total,
        "total_complaints": complaints,
        "complaints_this_month": this_month,
        "complaints_this_week": this_week,
        "severe_complaints": severe,
        "complaint_rate": safe_rate(complaints, total),
        "severe_rate": safe_rate(severe, total),
    }


def category_breakdown(frame: pd.DataFrame, complaints_only: bool = True) -> list[dict]:
    """Count per category, largest first. Every category is present, even at zero."""
    subset = frame[frame["is_complaint"]] if (complaints_only and len(frame)) else frame
    counts = subset["category"].value_counts() if len(subset) else pd.Series(dtype="int64")
    total = int(counts.sum())

    rows = [
        {
            "category": member.value,
            "label": CATEGORY_LABELS[member],
            "count": int(counts.get(member.value, 0)),
            "share": safe_rate(int(counts.get(member.value, 0)), total),
        }
        for member in FeedbackCategory
    ]
    rows.sort(key=lambda row: row["count"], reverse=True)
    return rows


def top_issues(frame: pd.DataFrame, limit: int = 2) -> list[dict]:
    """The most common complaint categories, "Other" excluded.

    "Other" is skipped because naming it as a route's top issue tells an
    operator nothing actionable.
    """
    rows = [
        row
        for row in category_breakdown(frame, complaints_only=True)
        if row["count"] > 0 and row["category"] != FeedbackCategory.OTHER.value
    ]
    return rows[:limit]


# ---------------------------------------------------------------------------
# Insights
# ---------------------------------------------------------------------------

# An insight sentence is only generated when it clears these bars, so the
# dashboard never states something the sample size cannot support.
MIN_FEEDBACK_FOR_INSIGHT = 10
MIN_SHARE_FOR_CATEGORY_INSIGHT = 0.25  # category must be >=25% of complaints


def _insight(key: str, text: str, tone: str, value: float | None = None, **extra) -> dict:
    return {"key": key, "text": text, "tone": tone, "value": value, **extra}


def route_insights(
    frame: pd.DataFrame,
    route_number: str,
    route_id: int | None = None,
    now=None,
    days: int = DEFAULT_COMPARISON_DAYS,
) -> list[dict]:
    """Sentences about a single route."""
    insights: list[dict] = []
    if len(frame) < MIN_FEEDBACK_FOR_INSIGHT:
        return insights

    comparison = compare_periods(frame, now=now, days=days)
    change = comparison["rating_change_pct"]
    if comparison["has_enough_data"] and change is not None:
        if comparison["status"] == TrendStatus.DETERIORATING.value:
            insights.append(
                _insight(
                    "rating_decline",
                    f"Route {route_number} average rating fell {abs(change):.1f}% "
                    f"compared with the previous {days} days.",
                    "negative",
                    change,
                    route_id=route_id,
                )
            )
        elif comparison["status"] == TrendStatus.IMPROVING.value:
            insights.append(
                _insight(
                    "rating_improvement",
                    f"Route {route_number} average rating rose {change:.1f}% "
                    f"compared with the previous {days} days.",
                    "positive",
                    change,
                    route_id=route_id,
                )
            )

    issues = top_issues(frame, limit=1)
    if issues and issues[0]["share"] >= MIN_SHARE_FOR_CATEGORY_INSIGHT:
        top = issues[0]
        insights.append(
            _insight(
                "dominant_category",
                f"{top['label']} accounts for {top['share'] * 100:.0f}% of complaints "
                f"on Route {route_number}.",
                "negative",
                top["share"],
                route_id=route_id,
                category=top["category"],
            )
        )

    worst = worst_time_slot(frame)
    if worst and worst["complaint_count"] > 0:
        insights.append(
            _insight(
                "worst_time_slot",
                f"{worst['label']} is the worst period on Route {route_number}, with "
                f"{worst['complaint_rate'] * 100:.0f}% of feedback in that window "
                f"being a complaint.",
                "negative",
                worst["complaint_rate"],
                route_id=route_id,
                time_slot=worst["time_slot"],
            )
        )

    return insights


def network_insights(
    frame: pd.DataFrame,
    route_lookup: dict[int, dict],
    now=None,
    days: int = DEFAULT_COMPARISON_DAYS,
) -> list[dict]:
    """Sentences about the network as a whole, plus the routes that stand out."""
    insights: list[dict] = []
    if len(frame) < MIN_FEEDBACK_FOR_INSIGHT:
        return insights

    summary = complaint_summary(frame, now=now)

    # Busiest complaint window across the whole network.
    worst = worst_time_slot(frame)
    if worst and worst["complaint_count"] > 0:
        insights.append(
            _insight(
                "network_worst_slot",
                f"{worst['label']} has the highest complaint density across the network "
                f"({worst['complaint_rate'] * 100:.0f}% of feedback in that window).",
                "negative",
                worst["complaint_rate"],
                time_slot=worst["time_slot"],
            )
        )

    # Largest complaint category network-wide.
    categories = [row for row in category_breakdown(frame) if row["count"] > 0]
    if categories and categories[0]["share"] >= MIN_SHARE_FOR_CATEGORY_INSIGHT:
        top = categories[0]
        insights.append(
            _insight(
                "network_top_category",
                f"{top['label']} is the largest complaint category network-wide at "
                f"{top['share'] * 100:.0f}% of all complaints.",
                "negative",
                top["share"],
                category=top["category"],
            )
        )

    # Route with the highest severe-complaint rate, among routes with enough data.
    severe_rates = []
    for route_id, route_frame in frame.groupby("route_id"):
        if len(route_frame) < MIN_FEEDBACK_FOR_INSIGHT:
            continue
        rate = safe_rate(int(route_frame["is_severe"].sum()), len(route_frame))
        severe_rates.append((int(route_id), rate))

    if severe_rates:
        worst_route_id, worst_rate = max(severe_rates, key=lambda item: item[1])
        if worst_rate > 0:
            number = route_lookup.get(worst_route_id, {}).get("route_number", worst_route_id)
            insights.append(
                _insight(
                    "worst_severe_rate",
                    f"Route {number} has the highest severe complaint rate at "
                    f"{worst_rate * 100:.0f}% of its feedback.",
                    "negative",
                    worst_rate,
                    route_id=worst_route_id,
                )
            )

    # How many routes are currently deteriorating.
    deteriorating = deteriorating_route_ids(frame, now=now, days=days)
    if deteriorating:
        insights.append(
            _insight(
                "deteriorating_count",
                f"{len(deteriorating)} route(s) show a rating decline of 10% or more "
                f"versus the previous {days} days.",
                "negative",
                len(deteriorating),
                route_ids=deteriorating,
            )
        )

    if summary["total_complaints"] == 0:
        insights.append(
            _insight(
                "no_complaints",
                "No feedback in the selected range meets the complaint threshold.",
                "positive",
                0,
            )
        )

    return insights
