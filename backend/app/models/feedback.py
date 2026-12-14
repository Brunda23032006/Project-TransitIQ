from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.trip import enum_column

# ---------------------------------------------------------------------------
# Enumerations stored on the feedback table
# ---------------------------------------------------------------------------


class FeedbackCategory(str, Enum):
    """The six complaint categories used by the case study."""

    CROWDING = "crowding"
    PUNCTUALITY = "punctuality"
    CLEANLINESS = "cleanliness"
    SERVICE_DRIVER = "service_driver"
    ROUTE_STOP = "route_stop"
    OTHER = "other"

    @property
    def label(self) -> str:
        return CATEGORY_LABELS[self]


CATEGORY_LABELS: dict["FeedbackCategory", str] = {
    FeedbackCategory.CROWDING: "Crowding",
    FeedbackCategory.PUNCTUALITY: "Punctuality",
    FeedbackCategory.CLEANLINESS: "Cleanliness",
    FeedbackCategory.SERVICE_DRIVER: "Service/Driver",
    FeedbackCategory.ROUTE_STOP: "Route/Stop",
    FeedbackCategory.OTHER: "Other",
}


class Severity(str, Enum):
    """Derived from how many of the five ratings are low. See analytics/severity.py."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

    @property
    def label(self) -> str:
        return SEVERITY_LABELS[self]


SEVERITY_LABELS: dict["Severity", str] = {
    Severity.LOW: "Low",
    Severity.MEDIUM: "Medium",
    Severity.HIGH: "High",
    Severity.CRITICAL: "Critical",
}

# Anything above LOW is counted as a complaint throughout the analytics engine.
COMPLAINT_SEVERITIES = (Severity.MEDIUM, Severity.HIGH, Severity.CRITICAL)
SEVERE_SEVERITIES = (Severity.HIGH, Severity.CRITICAL)


class ClassificationSource(str, Enum):
    """Records how a feedback row got its category, so the UI can be honest about it."""

    MANUAL = "manual"
    MODEL = "model"
    RULES = "rules"


class DataSource(str, Enum):
    """Separates generated demo rows from rows derived from the public dataset."""

    GENERATED = "generated"
    NYC_311 = "nyc_311"
    USER_SUBMITTED = "user_submitted"


# ---------------------------------------------------------------------------
# Feedback table
# ---------------------------------------------------------------------------

# The five rating dimensions the case study asks for. Kept in one place because
# the analytics engine, the severity rule and the API schemas all iterate over it.
RATING_FIELDS = (
    "overall_rating",
    "punctuality_rating",
    "cleanliness_rating",
    "crowding_rating",
    "driver_behavior_rating",
)


class Feedback(Base):
    __tablename__ = "feedback"
    __table_args__ = tuple(
        CheckConstraint(f"{field} BETWEEN 1 AND 5", name=f"ck_feedback_{field}_range")
        for field in RATING_FIELDS
    ) + (
        Index("ix_feedback_route_submitted", "route_id", "submitted_at"),
        Index("ix_feedback_category_severity", "category", "severity"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    route_id: Mapped[int] = mapped_column(
        ForeignKey("routes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    trip_id: Mapped[int | None] = mapped_column(
        ForeignKey("trips.id", ondelete="SET NULL"), index=True, nullable=True
    )
    bus_id: Mapped[int | None] = mapped_column(
        ForeignKey("buses.id", ondelete="SET NULL"), index=True, nullable=True
    )
    incident_id: Mapped[int | None] = mapped_column(
        ForeignKey("incidents.id", ondelete="SET NULL"), index=True, nullable=True
    )

    # All five ratings are 1-5. 1 is worst, 5 is best.
    overall_rating: Mapped[int] = mapped_column(Integer, nullable=False)
    punctuality_rating: Mapped[int] = mapped_column(Integer, nullable=False)
    cleanliness_rating: Mapped[int] = mapped_column(Integer, nullable=False)
    crowding_rating: Mapped[int] = mapped_column(Integer, nullable=False)
    driver_behavior_rating: Mapped[int] = mapped_column(Integer, nullable=False)

    category: Mapped[FeedbackCategory] = mapped_column(
        enum_column(FeedbackCategory), nullable=False, index=True
    )
    severity: Mapped[Severity] = mapped_column(
        enum_column(Severity, length=20), nullable=False, index=True
    )
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)

    # How the category was decided: typed by an admin, predicted by the model,
    # or matched by the keyword rules. Shown in the UI so nothing looks more
    # authoritative than it is.
    classified_by: Mapped[ClassificationSource] = mapped_column(
        enum_column(ClassificationSource, length=20),
        default=ClassificationSource.MANUAL,
        nullable=False,
    )
    # Marks which rows are generated demo data and which came from a real source.
    data_source: Mapped[DataSource] = mapped_column(
        enum_column(DataSource, length=20),
        default=DataSource.USER_SUBMITTED,
        nullable=False,
        index=True,
    )

    submitted_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True
    )

    route: Mapped["Route"] = relationship(back_populates="feedback")
    trip: Mapped["Trip | None"] = relationship(back_populates="feedback")
    bus: Mapped["Bus | None"] = relationship(back_populates="feedback")
    incident: Mapped["Incident | None"] = relationship(back_populates="feedback_items")
