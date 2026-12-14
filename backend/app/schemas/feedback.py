from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.feedback import ClassificationSource, DataSource, FeedbackCategory, Severity

RATING = Field(ge=1, le=5, description="1 = worst, 5 = best")


class FeedbackRatings(BaseModel):
    overall_rating: int = RATING
    punctuality_rating: int = RATING
    cleanliness_rating: int = RATING
    crowding_rating: int = RATING
    driver_behavior_rating: int = RATING


class FeedbackCreate(FeedbackRatings):
    route_id: int
    trip_id: int | None = None
    bus_id: int | None = None
    comment: str | None = Field(default=None, max_length=2000)

    # Both optional. Category is predicted from the comment when omitted;
    # severity is derived from the five ratings when omitted. Supplying either
    # one is treated as a manual override and recorded as such.
    category: FeedbackCategory | None = None
    severity: Severity | None = None

    submitted_at: datetime | None = Field(
        default=None, description="Defaults to now. Used by the seed script for history."
    )


class FeedbackUpdate(BaseModel):
    overall_rating: int | None = Field(default=None, ge=1, le=5)
    punctuality_rating: int | None = Field(default=None, ge=1, le=5)
    cleanliness_rating: int | None = Field(default=None, ge=1, le=5)
    crowding_rating: int | None = Field(default=None, ge=1, le=5)
    driver_behavior_rating: int | None = Field(default=None, ge=1, le=5)
    comment: str | None = Field(default=None, max_length=2000)
    category: FeedbackCategory | None = None
    severity: Severity | None = None


class FeedbackRead(FeedbackRatings):
    model_config = ConfigDict(from_attributes=True)

    id: int
    route_id: int
    trip_id: int | None
    bus_id: int | None
    comment: str | None
    category: FeedbackCategory
    severity: Severity
    classified_by: ClassificationSource
    data_source: DataSource
    submitted_at: datetime


class FeedbackDetail(FeedbackRead):
    """Adds the route labels the complaint explorer table needs."""

    route_number: str | None = None
    route_name: str | None = None
    is_complaint: bool
    time_slot: str | None = None
    time_slot_label: str | None = None


class ClassificationRead(BaseModel):
    category: str
    label: str
    source: str
    confidence: float | None


class ClassifyRequest(BaseModel):
    comment: str = Field(min_length=1, max_length=2000, examples=["The bus is always packed after 6 PM."])


class AIStatus(BaseModel):
    ai_enabled: bool
    model_available: bool
    model_path: str
    min_confidence: float
    active_strategy: str
