"""Response models for the analytics endpoints.

These mirror exactly what app/analytics/* returns. Where a payload has keys
that vary (the per-metric percentage changes, the score component breakdown),
the field is typed as a dict rather than invented structure.
"""

from datetime import datetime

from pydantic import BaseModel, Field


class RatingSummary(BaseModel):
    feedback_count: int
    average_overall_rating: float | None
    average_punctuality_rating: float | None
    average_cleanliness_rating: float | None
    average_crowding_rating: float | None
    average_driver_behavior_rating: float | None


class ComplaintSummary(BaseModel):
    total_feedback: int
    total_complaints: int
    complaints_this_month: int
    complaints_this_week: int
    severe_complaints: int
    complaint_rate: float = Field(description="Complaints / total feedback, 0-1")
    severe_rate: float = Field(description="High + critical / total feedback, 0-1")


class CategoryCount(BaseModel):
    category: str
    label: str
    count: int
    share: float


class SeverityCount(BaseModel):
    severity: str
    label: str
    count: int
    share: float


class TimeSlotStat(BaseModel):
    time_slot: str
    label: str
    feedback_count: int
    complaint_count: int
    severe_count: int
    complaint_rate: float
    average_overall_rating: float | None


class Insight(BaseModel):
    key: str
    text: str
    tone: str = Field(description="positive | negative | neutral")
    value: float | None = None
    route_id: int | None = None
    category: str | None = None
    time_slot: str | None = None
    route_ids: list[int] | None = None


class TrendPoint(BaseModel):
    period_start: datetime
    feedback_count: int
    complaint_count: int
    severe_count: int
    complaint_rate: float
    average_overall_rating: float | None
    average_punctuality_rating: float | None
    rating_moving_average: float | None


class TrendResponse(BaseModel):
    period: str
    route_id: int | None
    points: list[TrendPoint]


class PeriodComparison(BaseModel):
    period_days: int
    current_period_start: datetime
    current_period_end: datetime
    previous_period_start: datetime
    previous_period_end: datetime
    current: dict[str, float | int | None]
    previous: dict[str, float | int | None]
    changes: dict[str, float | None]
    rating_change_pct: float | None
    status: str = Field(description="improving | stable | deteriorating | insufficient_data")
    has_enough_data: bool
    min_feedback_per_period: int


class HealthScore(BaseModel):
    health_score: float | None
    feedback_count: int
    confident: bool
    reason: str | None = None
    components: dict = Field(
        default_factory=dict,
        description="raw / normalised / weighted_contribution values behind the score",
    )
    weights: dict[str, float] = Field(default_factory=dict)
    trend_status: str | None = None


class RouteRanking(HealthScore):
    rank: int
    route_id: int
    route_number: str
    route_name: str


class RouteSummary(BaseModel):
    """Everything the case study's example output needs for one route."""

    route_id: int
    route_number: str
    route_name: str
    ratings: RatingSummary
    complaints: ComplaintSummary
    top_issues: list[CategoryCount]
    worst_time_slot: TimeSlotStat | None
    categories: list[CategoryCount]
    severities: list[SeverityCount]
    time_slots: list[TimeSlotStat]
    health: HealthScore
    comparison: PeriodComparison
    insights: list[Insight]


class OverviewResponse(BaseModel):
    ratings: RatingSummary
    complaints: ComplaintSummary
    active_routes: int
    total_routes: int
    deteriorating_routes: int
    categories: list[CategoryCount]
    severities: list[SeverityCount]
    time_slots: list[TimeSlotStat]
    insights: list[Insight]
    generated_at: datetime


class RouteAnalyticsRow(BaseModel):
    """One row of the /analytics/routes table."""

    route_id: int
    route_number: str
    route_name: str
    active: bool
    feedback_count: int
    average_overall_rating: float | None
    complaint_count: int
    complaint_rate: float
    severe_count: int
    health_score: float | None
    confident: bool = Field(
        description="False when the route has fewer entries than needed for a reliable score"
    )
    trend_status: str
    rating_change_pct: float | None
    top_issue: str | None
    worst_time_slot: str | None


class MethodologyResponse(BaseModel):
    """Exposes the formula constants so the UI can show the working."""

    health_score_weights: dict[str, float]
    deterioration_threshold_pct: float
    improvement_threshold_pct: float
    min_feedback_per_period: int
    min_feedback_for_confident_score: int
    trend_saturation_pct: float
    low_rating_threshold: int
    time_slots: list[dict]
    severity_rule: dict[str, str]
