from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import (
    DateTime,
    Enum as SAEnum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.trip import enum_column


class DiversionType(str, Enum):
    FESTIVAL = "festival"
    PROCESSION = "procession"
    ROAD_CLOSURE = "road_closure"
    CONSTRUCTION = "construction"
    ACCIDENT = "accident"
    EMERGENCY = "emergency"
    VIP_MOVEMENT = "vip_movement"
    TRAFFIC_RESTRICTION = "traffic_restriction"


class DiversionStatus(str, Enum):
    DRAFT = "draft"
    SCHEDULED = "scheduled"
    ACTIVE = "active"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class Diversion(Base):
    __tablename__ = "diversions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    route_id: Mapped[int] = mapped_column(
        ForeignKey("routes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    diversion_type: Mapped[DiversionType] = mapped_column(
        enum_column(DiversionType, length=30),
        default=DiversionType.ROAD_CLOSURE,
        nullable=False,
    )
    status: Mapped[DiversionStatus] = mapped_column(
        enum_column(DiversionStatus, length=20),
        default=DiversionStatus.DRAFT,
        nullable=False,
        index=True,
    )
    start_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    summary: Mapped[str | None] = mapped_column(String(500), nullable=True)
    extra_distance_km: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    extra_duration_min: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    route: Mapped["Route"] = relationship(back_populates="diversions")
    skipped_stops: Mapped[list["DiversionSkippedStop"]] = relationship(
        back_populates="diversion", cascade="all, delete-orphan"
    )
    temporary_stops: Mapped[list["DiversionTempStop"]] = relationship(
        back_populates="diversion", cascade="all, delete-orphan", order_by="DiversionTempStop.sequence"
    )


class DiversionSkippedStop(Base):
    __tablename__ = "diversion_skipped_stops"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    diversion_id: Mapped[int] = mapped_column(
        ForeignKey("diversions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    stop_id: Mapped[int] = mapped_column(
        ForeignKey("stops.id", ondelete="CASCADE"), index=True, nullable=False
    )
    stop_name: Mapped[str] = mapped_column(String(120), nullable=False)
    alternative_stop_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    alternative_stop_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    notes: Mapped[str | None] = mapped_column(String(300), nullable=True)

    diversion: Mapped["Diversion"] = relationship(back_populates="skipped_stops")
    stop: Mapped["Stop"] = relationship()


class DiversionTempStop(Base):
    __tablename__ = "diversion_temp_stops"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    diversion_id: Mapped[int] = mapped_column(
        ForeignKey("diversions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    stop_name: Mapped[str] = mapped_column(String(120), nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    address: Mapped[str | None] = mapped_column(String(200), nullable=True)

    diversion: Mapped["Diversion"] = relationship(back_populates="temporary_stops")
