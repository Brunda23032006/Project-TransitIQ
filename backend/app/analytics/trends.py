"""Trend detection: feedback resampled into daily / weekly / monthly buckets.

Each bucket carries the average overall rating, the complaint count and a
moving average of the rating so a noisy daily line still shows direction.
"""

import pandas as pd

from app.analytics import safe_rate

TREND_PERIODS = ("daily", "weekly", "monthly")
PANDAS_RESAMPLE_RULE = {"daily": "D", "weekly": "W-MON", "monthly": "MS"}

# Window length for the moving average drawn alongside each trend line.
MOVING_AVERAGE_WINDOW = {"daily": 7, "weekly": 4, "monthly": 3}


def _rounded(value) -> float | None:
    return None if pd.isna(value) else round(float(value), 2)


def trend_series(frame: pd.DataFrame, period: str = "daily") -> list[dict]:
    """Resample feedback into buckets of the requested period."""
    if period not in PANDAS_RESAMPLE_RULE:
        raise ValueError(f"unsupported period: {period}")
    if not len(frame):
        return []

    indexed = frame.set_index("submitted_at").sort_index()
    resampled = indexed.resample(PANDAS_RESAMPLE_RULE[period]).agg(
        feedback_count=("id", "count"),
        complaint_count=("is_complaint", "sum"),
        severe_count=("is_severe", "sum"),
        average_overall_rating=("overall_rating", "mean"),
        average_punctuality_rating=("punctuality_rating", "mean"),
    )

    # min_periods=1 so the line starts at the first bucket instead of leaving
    # a gap at the left edge of the chart.
    resampled["rating_moving_average"] = (
        resampled["average_overall_rating"]
        .rolling(window=MOVING_AVERAGE_WINDOW[period], min_periods=1)
        .mean()
    )

    rows = []
    for timestamp, row in resampled.iterrows():
        count = int(row["feedback_count"])
        complaints = int(row["complaint_count"])
        rows.append(
            {
                "period_start": timestamp.to_pydatetime(),
                "feedback_count": count,
                "complaint_count": complaints,
                "severe_count": int(row["severe_count"]),
                "complaint_rate": safe_rate(complaints, count),
                "average_overall_rating": _rounded(row["average_overall_rating"]),
                "average_punctuality_rating": _rounded(row["average_punctuality_rating"]),
                "rating_moving_average": _rounded(row["rating_moving_average"]),
            }
        )
    return rows
