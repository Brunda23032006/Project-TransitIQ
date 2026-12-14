from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    Diversion,
    DiversionSkippedStop,
    DiversionStatus,
    DiversionTempStop,
    Route,
    Stop,
)
from app.schemas.diversion import DiversionCreate, DiversionUpdate
from app.services.route_service import NotFound


def list_diversions(
    db: Session,
    route_id: int | None = None,
    status: DiversionStatus | None = None,
) -> list[Diversion]:
    stmt = (
        select(Diversion)
        .options(
            selectinload(Diversion.route),
            selectinload(Diversion.skipped_stops),
            selectinload(Diversion.temporary_stops),
        )
        .order_by(Diversion.start_time.desc())
    )
    if route_id is not None:
        stmt = stmt.where(Diversion.route_id == route_id)
    if status is not None:
        stmt = stmt.where(Diversion.status == status)

    return list(db.execute(stmt).scalars().all())


def get_diversion(db: Session, diversion_id: int) -> Diversion:
    div = (
        db.execute(
            select(Diversion)
            .options(
                selectinload(Diversion.route),
                selectinload(Diversion.skipped_stops),
                selectinload(Diversion.temporary_stops),
            )
            .where(Diversion.id == diversion_id)
        )
        .scalar_one_or_none()
    )
    if div is None:
        raise NotFound(f"Diversion {diversion_id} not found")
    return div


def create_diversion(db: Session, payload: DiversionCreate) -> Diversion:
    route = db.get(Route, payload.route_id)
    if not route:
        raise NotFound(f"Route {payload.route_id} not found")

    div = Diversion(
        route_id=payload.route_id,
        title=payload.title,
        reason=payload.reason,
        diversion_type=payload.diversion_type,
        status=payload.status,
        start_time=payload.start_time,
        end_time=payload.end_time,
        summary=payload.summary,
        extra_distance_km=payload.extra_distance_km,
        extra_duration_min=payload.extra_duration_min,
    )
    db.add(div)
    db.flush()

    for s in payload.skipped_stops:
        db.add(
            DiversionSkippedStop(
                diversion_id=div.id,
                stop_id=s.stop_id,
                stop_name=s.stop_name,
                alternative_stop_name=s.alternative_stop_name,
                alternative_stop_id=s.alternative_stop_id,
                notes=s.notes,
            )
        )

    for ts in payload.temporary_stops:
        db.add(
            DiversionTempStop(
                diversion_id=div.id,
                stop_name=ts.stop_name,
                sequence=ts.sequence,
                latitude=ts.latitude,
                longitude=ts.longitude,
                address=ts.address,
            )
        )

    db.commit()
    return get_diversion(db, div.id)


def update_diversion(db: Session, diversion_id: int, payload: DiversionUpdate) -> Diversion:
    div = get_diversion(db, diversion_id)
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(div, field, val)
    db.commit()
    return get_diversion(db, diversion_id)


def delete_diversion(db: Session, diversion_id: int) -> None:
    div = get_diversion(db, diversion_id)
    db.delete(div)
    db.commit()
