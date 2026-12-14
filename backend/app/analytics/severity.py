"""Complaint definition, severity derivation and the severity distribution.

Two linked rules, both driven by the same "low rating" idea, so complaint
status and severity can never contradict each other:

    A rating of 2 or below is a LOW RATING.

    COMPLAINT: the feedback is a complaint when overall_rating is low.
               That is the passenger's own summary verdict on the trip.

    SEVERITY:  grades a complaint by how BROAD the dissatisfaction is, using
               low_count - how many of the five ratings are low.

        not a complaint (overall_rating >= 3)  -> low
        complaint, low_count <= 2              -> medium
        complaint, low_count 3-4               -> high
        complaint, low_count 5                 -> critical

    So severity == low is exactly the same statement as "not a complaint",
    and every complaint is medium or above.

Why overall_rating alone decides complaint status: an earlier version counted
any one low rating across the five dimensions as a complaint. With five
roughly independent ratings that fires on almost every submission - on the
seeded data it labelled 98% of feedback a complaint, which makes complaint
rate useless for comparing routes. Someone who rates a trip 4/5 overall but
2/5 on crowding is reporting one weak dimension, not filing a complaint.

Severity still reads all five dimensions, because a passenger who marks every
single dimension 1-2 is a materially different problem from one who is unhappy
overall but fine with the driver and the cleanliness.
"""

import pandas as pd

from app.analytics import safe_rate
from app.models.feedback import (
    COMPLAINT_SEVERITIES,
    RATING_FIELDS,
    SEVERE_SEVERITIES,
    SEVERITY_LABELS,
    Severity,
)

LOW_RATING_THRESHOLD = 2


# ---------------------------------------------------------------------------
# The rule
# ---------------------------------------------------------------------------


def is_low(rating: int | None) -> bool:
    return rating is not None and rating <= LOW_RATING_THRESHOLD


def count_low_ratings(ratings: dict[str, int]) -> int:
    """How many of the five rating dimensions are low."""
    return sum(1 for field in RATING_FIELDS if is_low(ratings.get(field)))


def derive_severity(ratings: dict[str, int]) -> Severity:
    """Map the five ratings onto a severity level."""
    if not is_low(ratings.get("overall_rating")):
        return Severity.LOW

    low_count = count_low_ratings(ratings)
    if low_count <= 2:
        return Severity.MEDIUM
    if low_count <= 4:
        return Severity.HIGH
    return Severity.CRITICAL


def is_complaint(severity: Severity) -> bool:
    return severity in COMPLAINT_SEVERITIES


def is_severe(severity: Severity) -> bool:
    return severity in SEVERE_SEVERITIES


# The wording GET /analytics/methodology publishes alongside the thresholds.
SEVERITY_RULE_DESCRIPTION = {
    "0 low ratings": "low (not counted as a complaint)",
    "1-2 low ratings": "medium",
    "3-4 low ratings": "high",
    "5 low ratings": "critical",
    "definition": f"a rating of {LOW_RATING_THRESHOLD} or below counts as low",
}


# ---------------------------------------------------------------------------
# The distribution
# ---------------------------------------------------------------------------


def severity_breakdown(frame: pd.DataFrame) -> list[dict]:
    """Count per severity level across all feedback (including low = not a complaint)."""
    counts = frame["severity"].value_counts() if len(frame) else pd.Series(dtype="int64")
    total = int(len(frame))

    return [
        {
            "severity": member.value,
            "label": SEVERITY_LABELS[member],
            "count": int(counts.get(member.value, 0)),
            "share": safe_rate(int(counts.get(member.value, 0)), total),
        }
        for member in Severity
    ]
