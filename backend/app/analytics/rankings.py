"""Route Health Score and the route ranking.

    Health Score = 100 x ( 0.35 x rating
                         + 0.20 x punctuality
                         + 0.20 x complaint
                         + 0.15 x severity
                         + 0.10 x trend )

Each of the five components is normalised to 0-1 where 1 is good, so the score
reads as "percent of best possible". The API returns the component values and
their weighted contributions alongside the score, so the number can always be
taken apart.

Normalisation:
    rating       (avg_overall_rating - 1) / 4      5/5 -> 1.0, 1/5 -> 0.0
    punctuality  (avg_punctuality - 1) / 4         same scale
    complaint    1 - complaint_rate                no complaints -> 1.0
    severity     1 - severe_rate                   no severe complaints -> 1.0
    trend        0.5 + rating_change_pct / 40      +20% -> 1.0, -20% -> 0.0, clamped

The trend component sits at a neutral 0.5 when there is not enough history to
compare periods, so a brand-new route is neither rewarded nor punished for it.
"""

import pandas as pd

from app.analytics import safe_mean, safe_rate
from app.analytics.deterioration import DEFAULT_COMPARISON_DAYS, compare_periods

# Five components, each normalised to 0-1 where 1 is good, combined with these
# weights and multiplied by 100. The weights must sum to 1.0 - enforced below.
HEALTH_SCORE_WEIGHTS: dict[str, float] = {
    "rating": 0.35,          # average overall rating - what passengers actually said
    "punctuality": 0.20,     # average punctuality rating - the operator's core promise
    "complaint_rate": 0.20,  # share of feedback that is a complaint
    "severity_rate": 0.15,   # share of feedback that is high/critical
    "trend": 0.10,           # direction of travel vs the previous period
}

assert abs(sum(HEALTH_SCORE_WEIGHTS.values()) - 1.0) < 1e-9, "health score weights must sum to 1"

RATING_MIN = 1
RATING_MAX = 5

# A route needs at least this much feedback before its score is presented
# without a warning. Below it the score is still returned but flagged.
MIN_FEEDBACK_FOR_CONFIDENT_SCORE = 10

# Caps the trend component so one wild swing cannot dominate the score.
# A +/-20% change in average rating saturates the component at 1.0 / 0.0.
TREND_SATURATION_PCT = 20.0

NEUTRAL_TREND_COMPONENT = 0.5


def normalise_rating(average: float | None) -> float | None:
    """Map a 1-5 average onto 0-1."""
    if average is None:
        return None
    return round((average - RATING_MIN) / (RATING_MAX - RATING_MIN), 4)


def normalise_trend(rating_change_pct: float | None) -> float:
    """Map a percentage change onto 0-1, saturating at +/-TREND_SATURATION_PCT."""
    if rating_change_pct is None:
        return NEUTRAL_TREND_COMPONENT
    scaled = NEUTRAL_TREND_COMPONENT + rating_change_pct / (2 * TREND_SATURATION_PCT)
    return round(min(1.0, max(0.0, scaled)), 4)


def route_health_score(frame: pd.DataFrame, now=None, days: int = DEFAULT_COMPARISON_DAYS) -> dict:
    """Score one route's feedback. Returns the score and every component behind it."""
    feedback_count = int(len(frame))
    if feedback_count == 0:
        return {
            "health_score": None,
            "feedback_count": 0,
            "confident": False,
            "reason": "no feedback recorded for this route",
            "components": {},
            "weights": dict(HEALTH_SCORE_WEIGHTS),
        }

    complaints = int(frame["is_complaint"].sum())
    severe = int(frame["is_severe"].sum())
    complaint_rate = safe_rate(complaints, feedback_count)
    severe_rate = safe_rate(severe, feedback_count)

    comparison = compare_periods(frame, now=now, days=days)
    rating_change_pct = comparison["rating_change_pct"] if comparison["has_enough_data"] else None

    raw = {
        "average_overall_rating": safe_mean(frame["overall_rating"]),
        "average_punctuality_rating": safe_mean(frame["punctuality_rating"]),
        "complaint_rate": complaint_rate,
        "severe_rate": severe_rate,
        "rating_change_pct": rating_change_pct,
    }

    normalised = {
        "rating": normalise_rating(raw["average_overall_rating"]) or 0.0,
        "punctuality": normalise_rating(raw["average_punctuality_rating"]) or 0.0,
        "complaint_rate": round(1 - complaint_rate, 4),
        "severity_rate": round(1 - severe_rate, 4),
        "trend": normalise_trend(rating_change_pct),
    }

    contributions = {
        name: round(HEALTH_SCORE_WEIGHTS[name] * value, 4)
        for name, value in normalised.items()
    }
    score = round(100 * sum(contributions.values()), 1)

    confident = feedback_count >= MIN_FEEDBACK_FOR_CONFIDENT_SCORE
    return {
        "health_score": score,
        "feedback_count": feedback_count,
        "confident": confident,
        "reason": None
        if confident
        else f"based on {feedback_count} feedback entries "
        f"(under the {MIN_FEEDBACK_FOR_CONFIDENT_SCORE} needed for a confident score)",
        "components": {
            "raw": raw,
            "normalised": normalised,
            "weighted_contribution": contributions,
        },
        "weights": dict(HEALTH_SCORE_WEIGHTS),
        "trend_status": comparison["status"],
    }


def rank_routes(
    frame: pd.DataFrame,
    route_lookup: dict[int, dict],
    now=None,
    days: int = DEFAULT_COMPARISON_DAYS,
) -> list[dict]:
    """Score every route that has feedback and sort best first.

    Routes with no feedback at all are appended at the end with a null score
    rather than dropped, so an admin can see they are unmeasured rather than
    assume they are fine.
    """
    scored: list[dict] = []
    grouped = frame.groupby("route_id") if len(frame) else []

    for route_id, route_frame in grouped:
        result = route_health_score(route_frame, now=now, days=days)
        info = route_lookup.get(int(route_id), {})
        scored.append(
            {
                "route_id": int(route_id),
                "route_number": info.get("route_number", str(route_id)),
                "route_name": info.get("route_name", ""),
                **result,
            }
        )

    scored.sort(key=lambda row: row["health_score"], reverse=True)

    measured_ids = {row["route_id"] for row in scored}
    unmeasured = [
        {
            "route_id": info["route_id"],
            "route_number": info["route_number"],
            "route_name": info["route_name"],
            **route_health_score(frame.iloc[0:0]),
        }
        for route_id, info in route_lookup.items()
        if route_id not in measured_ids
    ]

    ranked = scored + unmeasured
    for position, row in enumerate(ranked, start=1):
        row["rank"] = position
    return ranked
