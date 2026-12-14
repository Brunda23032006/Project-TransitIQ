from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import DateTime, Enum as SAEnum, ForeignKey, Index, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def enum_column(enum_cls, length: int = 30):
    """Store enums as VARCHAR + CHECK so SQLite and Postgres behave identically."""
    return SAEnum(
        enum_cls,
        native_enum=False,
        length=length,
        values_callable=lambda cls: [member.value for member in cls],
    )


class TripStatus(str, Enum):
    SCHEDULED = "scheduled"
    COMPLETED = "completed"
    DELAYED = "delayed"
    CANCELLED = "cancelled"


class Trip(Base):
    __tablename__ = "trips"
    __table_args__ = (
        Index("ix_trips_route_scheduled", "route_id", "scheduled_departure"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    route_id: Mapped[int] = mapped_column(
        ForeignKey("routes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    bus_id: Mapped[int | None] = mapped_column(
        ForeignKey("buses.id", ondelete="SET NULL"), index=True, nullable=True
    )

    scheduled_departure: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    actual_departure: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    scheduled_arrival: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    actual_arrival: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    status: Mapped[TripStatus] = mapped_column(
        enum_column(TripStatus, length=20),
        default=TripStatus.SCHEDULED,
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    route: Mapped["Route"] = relationship(back_populates="trips")
    bus: Mapped["Bus | None"] = relationship(back_populates="trips")
    feedback: Mapped[list["Feedback"]] = relationship(back_populates="trip")

    @property
    def departure_delay_minutes(self) -> float | None:
        """Positive means the bus left late. Not stored - derived on read."""
        if self.actual_departure is None:
            return None
        delta = self.actual_departure - self.scheduled_departure
        return round(delta.total_seconds() / 60, 1)

    @property
    def arrival_delay_minutes(self) -> float | None:
        if self.actual_arrival is None:
            return None
        delta = self.actual_arrival - self.scheduled_arrival
        return round(delta.total_seconds() / 60, 1)
