"""Route and stop persistence. Routers call these and shape the HTTP response."""

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.models import Route, Stop
from app.schemas.route import RouteCreate, RouteUpdate, StopCreate


class NotFound(Exception):
    def __init__(self, detail: str):
        self.detail = detail
        super().__init__(detail)


class Conflict(Exception):
    def __init__(self, detail: str):
        self.detail = detail
        super().__init__(detail)


def get_route(db: Session, route_id: int) -> Route:
    route = db.get(Route, route_id)
    if route is None:
        raise NotFound(f"Route {route_id} not found")
    return route


def get_route_with_stops(db: Session, route_id: int) -> Route:
    route = db.execute(
        select(Route).options(selectinload(Route.stops)).where(Route.id == route_id)
    ).scalar_one_or_none()
    if route is None:
        raise NotFound(f"Route {route_id} not found")
    return route


def list_routes(
    db: Session,
    active: bool | None = None,
    search: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Route], int]:
    """Filtered, paginated routes plus the total ignoring pagination."""
    stmt = select(Route)
    count_stmt = select(func.count()).select_from(Route)

    if active is not None:
        stmt = stmt.where(Route.active.is_(active))
        count_stmt = count_stmt.where(Route.active.is_(active))
    if search:
        pattern = f"%{search}%"
        condition = Route.route_number.ilike(pattern) | Route.route_name.ilike(pattern)
        stmt = stmt.where(condition)
        count_stmt = count_stmt.where(condition)

    total = db.execute(count_stmt).scalar_one()
    # Route numbers are strings ("42", "N12"); ordering by length first keeps
    # "7" before "12" instead of after "60".
    rows = (
        db.execute(
            stmt.order_by(func.length(Route.route_number), Route.route_number)
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )
    return list(rows), total


def create_route(db: Session, payload: RouteCreate) -> Route:
    route = Route(**payload.model_dump())
    db.add(route)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise Conflict(f"Route number '{payload.route_number}' already exists")
    db.refresh(route)
    return route


def update_route(db: Session, route_id: int, payload: RouteUpdate) -> Route:
    route = get_route(db, route_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(route, field, value)
    db.commit()
    db.refresh(route)
    return route


def delete_route(db: Session, route_id: int) -> None:
    route = get_route(db, route_id)
    db.delete(route)
    db.commit()


def list_stops(db: Session, route_id: int) -> list[Stop]:
    get_route(db, route_id)
    rows = db.execute(
        select(Stop).where(Stop.route_id == route_id).order_by(Stop.sequence)
    ).scalars().all()
    return list(rows)


def create_stop(db: Session, route_id: int, payload: StopCreate) -> Stop:
    get_route(db, route_id)
    stop = Stop(route_id=route_id, **payload.model_dump())
    db.add(stop)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise Conflict(f"Route {route_id} already has a stop at sequence {payload.sequence}")
    db.refresh(stop)
    return stop
