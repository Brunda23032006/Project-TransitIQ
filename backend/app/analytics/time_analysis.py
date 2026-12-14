"""Time-of-day analysis: the slot definitions, per-slot metrics and the worst period.

The hour is taken from submitted_at. Slots are chosen to match a bus operator's
working day: two commute peaks, the quieter blocks between them, and one
overnight bucket. Together they cover all 24 hours exactly once.
"""

from dataclasses import dataclass

import pandas as pd

from app.analytics import safe_mean, safe_rate


@dataclass(frozen=True)
class TimeSlot:
    key: str
    label: str
    start_hour: int
    end_hour: int  # exclusive

    @property
    def wraps_midnight(self) -> bool:
        return self.end_hour <= self.start_hour

    def contains(self, hour: int) -> bool:
        if self.wraps_midnight:
            return hour >= self.start_hour or hour < self.end_hour
        return self.start_hour <= hour < self.end_hour

    def as_dict(self) -> dict:
        return {
            "key": self.key,
            "label": self.label,
            "start_hour": self.start_hour,
            "end_hour": self.end_hour,
        }


TIME_SLOTS: tuple[TimeSlot, ...] = (
    TimeSlot("06_08", "6-8 AM", 6, 8),
    TimeSlot("08_10", "8-10 AM", 8, 10),
    TimeSlot("10_13", "10 AM-1 PM", 10, 13),
    TimeSlot("13_16", "1-4 PM", 13, 16),
    TimeSlot("16_19", "4-7 PM", 16, 19),
    TimeSlot("19_22", "7-10 PM", 19, 22),
    TimeSlot("22_06", "10 PM-6 AM", 22, 6),
)

SLOT_BY_KEY = {slot.key: slot for slot in TIME_SLOTS}

# A slot needs at least this many feedback entries before it can be named the
# worst period, so two overnight complaints cannot produce a "100%" verdict.
MIN_FEEDBACK_FOR_WORST_SLOT = 5


def slot_for_hour(hour: int) -> TimeSlot:
    for slot in TIME_SLOTS:
        if slot.contains(hour):
            return slot
    # Unreachable: the slots cover all 24 hours. Kept so the function is total.
    return TIME_SLOTS[-1]


def time_slot_breakdown(frame: pd.DataFrame) -> list[dict]:
    """Feedback volume, complaint count, complaint rate and average rating per slot."""
    rows = []
    for slot in TIME_SLOTS:
        subset = frame[frame["time_slot"] == slot.key] if len(frame) else frame
        count = int(len(subset))
        complaints = int(subset["is_complaint"].sum()) if count else 0
        severe = int(subset["is_severe"].sum()) if count else 0
        rows.append(
            {
                "time_slot": slot.key,
                "label": slot.label,
                "feedback_count": count,
                "complaint_count": complaints,
                "severe_count": severe,
                "complaint_rate": safe_rate(complaints, count),
                "average_overall_rating": safe_mean(subset["overall_rating"]) if count else None,
            }
        )
    return rows


def worst_time_slot(
    frame: pd.DataFrame, min_feedback: int = MIN_FEEDBACK_FOR_WORST_SLOT
) -> dict | None:
    """The slot with the highest complaint rate.

    Rate, not raw count, so a busy slot is not flagged purely for being busy.
    Slots with fewer than min_feedback rows are ignored; ties break on the
    larger complaint count, so the more consequential slot wins.
    """
    candidates = [
        row for row in time_slot_breakdown(frame) if row["feedback_count"] >= min_feedback
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda row: (row["complaint_rate"], row["complaint_count"]))
