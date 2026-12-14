from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.trip import enum_column


class IncidentStatus(str, Enum):
    NEW = "new"
    ACKNOWLEDGED = "acknowledged"
    INVESTIGATING = "investigating"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"


class Incident(Base):
    __tablename__ = "incidents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    route_id: Mapped[int | None] = mapped_column(
        ForeignKey("routes.id", ondelete="SET NULL"), index=True, nullable=True
    )
    stop_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False, default="other")
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    status: Mapped[IncidentStatus] = mapped_column(
        enum_column(IncidentStatus, length=20),
        default=IncidentStatus.NEW,
        nullable=False,
        index=True,
    )
    report_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    first_reported_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    last_reported_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_conflict: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    conflict_details: Mapped[str | None] = mapped_column(Text, nullable=True)

    route: Mapped["Route | None"] = relationship()
    feedback_items: Mapped[list["Feedback"]] = relationship(back_populates="incident")
