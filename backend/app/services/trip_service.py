"""Trip and bus (fleet) persistence. Routers call these and shape the HTTP response."""

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Bus, Route, Trip, TripStatus
from app.schemas.trip import BusCreate, BusUpdate, TripCreate, TripUpdate
from app.services.route_service import Conflict, NotFound


class ValidationProblem(Exception):
    """A referenced row does not exist or the times do not line up."""

    def __init__(self, detail: str):
        self.detail = detail
        super().__init__(detail)


# ---------------------------------------------------------------------------
# Trips
# ---------------------------------------------------------------------------


def get_trip(db: Session, trip_id: int) -> Trip:
    trip = db.get(Trip, trip_id)
    if trip is None:
        raise NotFound(f"Trip {trip_id} not found")
    return trip


def list_trips(
    db: Session,
    route_id: int | None = None,
    bus_id: int | None = None,
    status: TripStatus | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Trip], int]:
    """Filtered, paginated trips (latest departure first) plus the total."""
    conditions = []
    if route_id is not None:
        conditions.append(Trip.route_id == route_id)
    if bus_id is not None:
        conditions.append(Trip.bus_id == bus_id)
    if status is not None:
        conditions.append(Trip.status == status)
    if start_date is not None:
        conditions.append(Trip.scheduled_departure >= start_date)
    if end_date is not None:
        conditions.append(Trip.scheduled_departure <= end_date)

    stmt = select(Trip).where(*conditions)
    count_stmt = select(func.count()).select_from(Trip).where(*conditions)

    total = db.execute(count_stmt).scalar_one()
    rows = (
        db.execute(stmt.order_by(Trip.scheduled_departure.desc()).limit(limit).offset(offset))
        .scalars()
        .all()
    )
    return list(rows), total


def create_trip(db: Session, payload: TripCreate) -> Trip:
    if db.get(Route, payload.route_id) is None:
        raise ValidationProblem(f"Route {payload.route_id} does not exist")
    if payload.bus_id is not None and db.get(Bus, payload.bus_id) is None:
        raise ValidationProblem(f"Bus {payload.bus_id} does not exist")

    trip = Trip(**payload.model_dump())
    db.add(trip)
    db.commit()
    db.refresh(trip)
    return trip


def update_trip(db: Session, trip_id: int, payload: TripUpdate) -> Trip:
    trip = get_trip(db, trip_id)
    updates = payload.model_dump(exclude_unset=True)

    new_bus_id = updates.get("bus_id")
    if new_bus_id is not None and db.get(Bus, new_bus_id) is None:
        raise ValidationProblem(f"Bus {new_bus_id} does not exist")

    for field, value in updates.items():
        setattr(trip, field, value)

    if trip.scheduled_arrival <= trip.scheduled_departure:
        db.rollback()
        raise ValidationProblem("scheduled_arrival must be after scheduled_departure")

    db.commit()
    db.refresh(trip)
    return trip


def delete_trip(db: Session, trip_id: int) -> None:
    trip = get_trip(db, trip_id)
    db.delete(trip)
    db.commit()


# ---------------------------------------------------------------------------
# Buses
# ---------------------------------------------------------------------------


def get_bus(db: Session, bus_id: int) -> Bus:
    bus = db.get(Bus, bus_id)
    if bus is None:
        raise NotFound(f"Bus {bus_id} not found")
    return bus


def list_buses(
    db: Session, active: bool | None = None, limit: int = 50, offset: int = 0
) -> tuple[list[Bus], int]:
    stmt = select(Bus)
    count_stmt = select(func.count()).select_from(Bus)
    if active is not None:
        stmt = stmt.where(Bus.active.is_(active))
        count_stmt = count_stmt.where(Bus.active.is_(active))

    total = db.execute(count_stmt).scalar_one()
    rows = (
        db.execute(stmt.order_by(Bus.registration_number).limit(limit).offset(offset))
        .scalars()
        .all()
    )
    return list(rows), total


def create_bus(db: Session, payload: BusCreate) -> Bus:
    bus = Bus(**payload.model_dump())
    db.add(bus)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise Conflict(f"Registration {payload.registration_number} already exists")
    db.refresh(bus)
    return bus


def update_bus(db: Session, bus_id: int, payload: BusUpdate) -> Bus:
    bus = get_bus(db, bus_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(bus, field, value)
    db.commit()
    db.refresh(bus)
    return bus


def delete_bus(db: Session, bus_id: int) -> None:
    bus = get_bus(db, bus_id)
    db.delete(bus)
    db.commit()
