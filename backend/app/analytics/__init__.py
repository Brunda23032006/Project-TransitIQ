"""Analytics engine.

Every module here takes the pandas DataFrame produced by overview.load_feedback
and tolerates an empty one: averages come back as None rather than NaN, and
rates are 0.0 rather than a division by zero.

    overview        SQL -> DataFrame, rating/complaint summaries, categories, insights
    severity        the complaint/severity rule and the severity distribution
    time_analysis   time slots, per-slot metrics, worst period
    trends          daily / weekly / monthly series with a moving average
    deterioration   equal-window period comparison and the trend label
    rankings        the Route Health Score and the route ranking

The small numeric helpers below are shared by all of them and deliberately
import nothing from the package, so no module can end up in an import cycle.
"""

import pandas as pd

RATING_COLUMNS = [
    "overall_rating",
    "punctuality_rating",
    "cleanliness_rating",
    "crowding_rating",
    "driver_behavior_rating",
]


def safe_mean(series: pd.Series, digits: int = 2) -> float | None:
    """Mean of a possibly-empty series, rounded, with NaN turned into None."""
    if series is None or len(series) == 0:
        return None
    value = series.mean()
    if pd.isna(value):
        return None
    return round(float(value), digits)


def safe_rate(numerator: int, denominator: int, digits: int = 4) -> float:
    """Share in 0-1. An empty denominator is 0.0, never an exception."""
    if not denominator:
        return 0.0
    return round(numerator / denominator, digits)


def percentage_change(current: float | None, previous: float | None, digits: int = 2) -> float | None:
    """Percent change from previous to current. None when it cannot be computed."""
    if current is None or previous is None or previous == 0:
        return None
    return round((current - previous) / abs(previous) * 100, digits)
