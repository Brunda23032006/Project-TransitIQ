from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Route(Base):
    __tablename__ = "routes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    route_number: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=False)
    route_name: Mapped[str] = mapped_column(String(150), nullable=False)
    origin: Mapped[str] = mapped_column(String(120), nullable=False)
    destination: Mapped[str] = mapped_column(String(120), nullable=False)
    distance_km: Mapped[float] = mapped_column(Float, default=10.0, nullable=False)
    estimated_duration_min: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    stops: Mapped[list["Stop"]] = relationship(
        back_populates="route", cascade="all, delete-orphan", order_by="Stop.sequence"
    )
    trips: Mapped[list["Trip"]] = relationship(back_populates="route", cascade="all, delete-orphan")
    feedback: Mapped[list["Feedback"]] = relationship(
        back_populates="route", cascade="all, delete-orphan"
    )
    diversions: Mapped[list["Diversion"]] = relationship(
        back_populates="route", cascade="all, delete-orphan"
    )
