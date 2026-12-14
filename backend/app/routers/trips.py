"""Trips, and the buses (fleet) that run them."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import get_db
from app.models import Trip, TripStatus
from app.schemas import Message, Page
from app.schemas.trip import (
    BusCreate,
    BusRead,
    BusUpdate,
    TripCreate,
    TripRead,
    TripUpdate,
)
from app.routers import require_admin
from app.services import trip_service
from app.services.route_service import Conflict, NotFound
from app.services.trip_service import ValidationProblem

router = APIRouter(tags=["Trips"])


def to_trip_read(trip: Trip) -> TripRead:
    # The two delay fields are properties on the model, so build the response
    # explicitly rather than relying on from_attributes.
    return TripRead(
        id=trip.id,
        route_id=trip.route_id,
        bus_id=trip.bus_id,
        scheduled_departure=trip.scheduled_departure,
        scheduled_arrival=trip.scheduled_arrival,
        actual_departure=trip.actual_departure,
        actual_arrival=trip.actual_arrival,
        status=trip.status,
        created_at=trip.created_at,
        departure_delay_minutes=trip.departure_delay_minutes,
        arrival_delay_minutes=trip.arrival_delay_minutes,
    )


# ---------------------------------------------------------------------------
# /trips
# ---------------------------------------------------------------------------


@router.get("/trips", response_model=Page[TripRead], summary="List trips")
def list_trips(
    db: Session = Depends(get_db),
    route_id: int | None = Query(default=None),
    bus_id: int | None = Query(default=None),
    trip_status: TripStatus | None = Query(default=None, alias="status"),
    start_date: datetime | None = Query(default=None, description="scheduled_departure >= this"),
    end_date: datetime | None = Query(default=None, description="scheduled_departure <= this"),
    limit: int = Query(default=settings.DEFAULT_PAGE_SIZE, ge=1, le=settings.MAX_PAGE_SIZE),
    offset: int = Query(default=0, ge=0),
):
    rows, total = trip_service.list_trips(
        db,
        route_id=route_id,
        bus_id=bus_id,
        status=trip_status,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        offset=offset,
    )
    return Page[TripRead].build([to_trip_read(t) for t in rows], total, limit, offset)


@router.get("/trips/{trip_id}", response_model=TripRead, summary="Get one trip")
def get_trip(trip_id: int, db: Session = Depends(get_db)):
    try:
        return to_trip_read(trip_service.get_trip(db, trip_id))
    except NotFound as problem:
        raise HTTPException(status.HTTP_404_NOT_FOUND, problem.detail)


@router.post(
    "/trips", response_model=TripRead, status_code=status.HTTP_201_CREATED, summary="Create a trip"
)
def create_trip(payload: TripCreate, db: Session = Depends(get_db)):
    try:
        return to_trip_read(trip_service.create_trip(db, payload))
    except ValidationProblem as problem:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, problem.detail)


@router.put("/trips/{trip_id}", response_model=TripRead, summary="Update a trip")
def update_trip(trip_id: int, payload: TripUpdate, db: Session = Depends(get_db)):
    try:
        return to_trip_read(trip_service.update_trip(db, trip_id, payload))
    except NotFound as problem:
        raise HTTPException(status.HTTP_404_NOT_FOUND, problem.detail)
    except ValidationProblem as problem:
        code = (
            status.HTTP_422_UNPROCESSABLE_ENTITY
            if "scheduled_arrival" in problem.detail
            else status.HTTP_400_BAD_REQUEST
        )
        raise HTTPException(code, problem.detail)


@router.delete(
    "/trips/{trip_id}",
    response_model=Message,
    summary="Delete a trip",
    dependencies=[Depends(require_admin)],
)
def delete_trip(trip_id: int, db: Session = Depends(get_db)):
    try:
        trip_service.delete_trip(db, trip_id)
    except NotFound as problem:
        raise HTTPException(status.HTTP_404_NOT_FOUND, problem.detail)
    return Message(detail=f"Trip {trip_id} deleted")


# ---------------------------------------------------------------------------
# /buses
# ---------------------------------------------------------------------------


@router.get("/buses", response_model=Page[BusRead], summary="List buses", tags=["Buses"])
def list_buses(
    db: Session = Depends(get_db),
    active: bool | None = Query(default=None),
    limit: int = Query(default=settings.DEFAULT_PAGE_SIZE, ge=1, le=settings.MAX_PAGE_SIZE),
    offset: int = Query(default=0, ge=0),
):
    rows, total = trip_service.list_buses(db, active=active, limit=limit, offset=offset)
    return Page[BusRead].build([BusRead.model_validate(b) for b in rows], total, limit, offset)


@router.get("/buses/{bus_id}", response_model=BusRead, summary="Get one bus", tags=["Buses"])
def get_bus(bus_id: int, db: Session = Depends(get_db)):
    try:
        return BusRead.model_validate(trip_service.get_bus(db, bus_id))
    except NotFound as problem:
        raise HTTPException(status.HTTP_404_NOT_FOUND, problem.detail)


@router.post(
    "/buses",
    response_model=BusRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a bus",
    tags=["Buses"],
)
def create_bus(payload: BusCreate, db: Session = Depends(get_db)):
    try:
        return BusRead.model_validate(trip_service.create_bus(db, payload))
    except Conflict as problem:
        raise HTTPException(status.HTTP_409_CONFLICT, problem.detail)


@router.put("/buses/{bus_id}", response_model=BusRead, summary="Update a bus", tags=["Buses"])
def update_bus(bus_id: int, payload: BusUpdate, db: Session = Depends(get_db)):
    try:
        return BusRead.model_validate(trip_service.update_bus(db, bus_id, payload))
    except NotFound as problem:
        raise HTTPException(status.HTTP_404_NOT_FOUND, problem.detail)


@router.delete(
    "/buses/{bus_id}",
    response_model=Message,
    summary="Delete a bus",
    tags=["Buses"],
    dependencies=[Depends(require_admin)],
)
def delete_bus(bus_id: int, db: Session = Depends(get_db)):
    try:
        trip_service.delete_bus(db, bus_id)
    except NotFound as problem:
        raise HTTPException(status.HTTP_404_NOT_FOUND, problem.detail)
    return Message(detail=f"Bus {bus_id} deleted")
