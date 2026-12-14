"""Deterioration detection: current window vs the previous one.

Two windows of equal length are compared: the last N calendar days including
today ("current") against the N days immediately before ("previous"). Equal
lengths matter - comparing a 30-day window against a 60-day one would make
complaint volume look halved for no real reason. Windows start at midnight, so
the result is the same whenever during the day it is computed.

    rating_change_pct = (current_avg - previous_avg) / previous_avg x 100

    <= -10%                          deteriorating
    >= +10%                          improving
    otherwise                        stable
    < 5 entries in either window     insufficient_data
"""

from datetime import datetime, timedelta
from enum import Enum

import pandas as pd

from app.analytics import RATING_COLUMNS, percentage_change, safe_mean, safe_rate


class TrendStatus(str, Enum):
    IMPROVING = "improving"
    STABLE = "stable"
    DETERIORATING = "deteriorating"
    INSUFFICIENT_DATA = "insufficient_data"


# Default comparison window. "Current" is the last N days, "previous" is the
# N days before that, so the two windows are always the same length.
DEFAULT_COMPARISON_DAYS = 30

# A route is only labelled if BOTH windows contain at least this many rows.
# Otherwise the status is insufficient_data - we do not guess from 2 reviews.
MIN_FEEDBACK_PER_PERIOD = 5

# Percentage change in average overall rating that triggers a label.
# +/-10% on a 1-5 scale is roughly a third of a star at typical rating levels,
# which is large enough not to be sampling noise at our volumes.
DETERIORATION_PCT_THRESHOLD = -10.0
IMPROVEMENT_PCT_THRESHOLD = 10.0


def _window_metrics(frame: pd.DataFrame) -> tuple[dict, dict]:
    """Metrics for one window: (rounded for display, full precision for arithmetic).

    The percentage changes are computed from the precise values. Rounding the
    two means to 2 dp first can move a change by several tenths of a percent,
    enough to flip a route sitting on the +/-10% threshold.
    """
    count = int(len(frame))
    complaints = int(frame["is_complaint"].sum()) if count else 0
    severe = int(frame["is_severe"].sum()) if count else 0
    precise = {
        "feedback_count": count,
        "complaint_count": complaints,
        "severe_count": severe,
        "complaint_rate": complaints / count if count else 0.0,
        "severe_rate": severe / count if count else 0.0,
    }
    for column in RATING_COLUMNS:
        precise[column] = safe_mean(frame[column], digits=10)

    display = dict(precise)
    display["complaint_rate"] = safe_rate(complaints, count)
    display["severe_rate"] = safe_rate(severe, count)
    for column in RATING_COLUMNS:
        display[column] = safe_mean(frame[column])
    return display, precise


def classify_trend(rating_change_pct: float | None, enough_data: bool) -> TrendStatus:
    """Turn a percentage change into a label, refusing to guess on thin data."""
    if not enough_data or rating_change_pct is None:
        return TrendStatus.INSUFFICIENT_DATA
    if rating_change_pct <= DETERIORATION_PCT_THRESHOLD:
        return TrendStatus.DETERIORATING
    if rating_change_pct >= IMPROVEMENT_PCT_THRESHOLD:
        return TrendStatus.IMPROVING
    return TrendStatus.STABLE


def compare_periods(
    frame: pd.DataFrame,
    now: datetime | None = None,
    days: int = DEFAULT_COMPARISON_DAYS,
) -> dict:
    """Current window vs previous window, with a status label.

    Returns the raw metrics for both windows alongside the percentage changes,
    so the UI can show the working rather than just the verdict.
    """
    now = now or datetime.now()
    # Windows are aligned to whole calendar days: "the last 30 days" means
    # today plus the 29 days before it, from midnight. Anchoring on the clock
    # time instead would make the figures drift through the day as rows slip
    # across a boundary that moves minute by minute.
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    current_start = today - timedelta(days=days - 1)
    previous_start = current_start - timedelta(days=days)

    if len(frame):
        current = frame[(frame["submitted_at"] >= current_start) & (frame["submitted_at"] <= now)]
        previous = frame[
            (frame["submitted_at"] >= previous_start) & (frame["submitted_at"] < current_start)
        ]
    else:
        current = frame
        previous = frame

    current_metrics, current_precise = _window_metrics(current)
    previous_metrics, previous_precise = _window_metrics(previous)

    # Percentage change for every metric that exists in both windows.
    changes: dict[str, float | None] = {
        f"{key}_change_pct": percentage_change(current_precise[key], previous_precise[key])
        for key in current_precise
    }

    enough_data = (
        current_metrics["feedback_count"] >= MIN_FEEDBACK_PER_PERIOD
        and previous_metrics["feedback_count"] >= MIN_FEEDBACK_PER_PERIOD
    )
    # The headline change is only published when both windows clear the
    # sample floor; the per-metric changes above stay visible as the working.
    rating_change_pct = changes.get("overall_rating_change_pct") if enough_data else None
    status = classify_trend(rating_change_pct, enough_data)

    return {
        "period_days": days,
        "current_period_start": current_start,
        "current_period_end": now,
        "previous_period_start": previous_start,
        "previous_period_end": current_start,
        "current": current_metrics,
        "previous": previous_metrics,
        "changes": changes,
        "rating_change_pct": rating_change_pct,
        "status": status.value,
        "has_enough_data": enough_data,
        "min_feedback_per_period": MIN_FEEDBACK_PER_PERIOD,
    }


def is_deteriorating(frame: pd.DataFrame, now: datetime | None = None,
                     days: int = DEFAULT_COMPARISON_DAYS) -> bool:
    return compare_periods(frame, now=now, days=days)["status"] == TrendStatus.DETERIORATING.value


def deteriorating_route_ids(frame: pd.DataFrame, now: datetime | None = None,
                            days: int = DEFAULT_COMPARISON_DAYS) -> list[int]:
    """Every route in the frame whose current window is labelled deteriorating."""
    if not len(frame):
        return []
    return [
        int(route_id)
        for route_id, route_frame in frame.groupby("route_id")
        if is_deteriorating(route_frame, now=now, days=days)
    ]
