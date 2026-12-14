from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import get_db
from app.schemas import Message, Page
from app.schemas.route import (
    RouteCreate,
    RouteDetail,
    RouteRead,
    RouteUpdate,
    StopCreate,
    StopRead,
)
from app.routers import require_admin
from app.services import route_service
from app.services.route_service import Conflict, NotFound

router = APIRouter(prefix="/routes", tags=["Routes"])


@router.get("", response_model=Page[RouteRead], summary="List routes")
def list_routes(
    db: Session = Depends(get_db),
    active: bool | None = Query(default=None, description="Filter by active flag"),
    search: str | None = Query(default=None, description="Match route number or name"),
    limit: int = Query(default=settings.DEFAULT_PAGE_SIZE, ge=1, le=settings.MAX_PAGE_SIZE),
    offset: int = Query(default=0, ge=0),
):
    rows, total = route_service.list_routes(
        db, active=active, search=search, limit=limit, offset=offset
    )
    return Page[RouteRead].build([RouteRead.model_validate(r) for r in rows], total, limit, offset)


@router.get("/{route_id}", response_model=RouteDetail, summary="Get one route with its stops")
def get_route(route_id: int, db: Session = Depends(get_db)):
    try:
        return RouteDetail.model_validate(route_service.get_route_with_stops(db, route_id))
    except NotFound as problem:
        raise HTTPException(status.HTTP_404_NOT_FOUND, problem.detail)


@router.post("", response_model=RouteRead, status_code=status.HTTP_201_CREATED, summary="Create a route")
def create_route(payload: RouteCreate, db: Session = Depends(get_db)):
    try:
        return RouteRead.model_validate(route_service.create_route(db, payload))
    except Conflict as problem:
        raise HTTPException(status.HTTP_409_CONFLICT, problem.detail)


@router.put("/{route_id}", response_model=RouteRead, summary="Update a route")
def update_route(route_id: int, payload: RouteUpdate, db: Session = Depends(get_db)):
    try:
        return RouteRead.model_validate(route_service.update_route(db, route_id, payload))
    except NotFound as problem:
        raise HTTPException(status.HTTP_404_NOT_FOUND, problem.detail)


@router.delete(
    "/{route_id}",
    response_model=Message,
    summary="Delete a route and its feedback",
    dependencies=[Depends(require_admin)],
)
def delete_route(route_id: int, db: Session = Depends(get_db)):
    try:
        route_service.delete_route(db, route_id)
    except NotFound as problem:
        raise HTTPException(status.HTTP_404_NOT_FOUND, problem.detail)
    return Message(detail=f"Route {route_id} deleted")


@router.get("/{route_id}/stops", response_model=list[StopRead], summary="List stops on a route")
def list_stops(route_id: int, db: Session = Depends(get_db)):
    try:
        return [StopRead.model_validate(s) for s in route_service.list_stops(db, route_id)]
    except NotFound as problem:
        raise HTTPException(status.HTTP_404_NOT_FOUND, problem.detail)


@router.post(
    "/{route_id}/stops",
    response_model=StopRead,
    status_code=status.HTTP_201_CREATED,
    summary="Add a stop to a route",
)
def create_stop(route_id: int, payload: StopCreate, db: Session = Depends(get_db)):
    try:
        return StopRead.model_validate(route_service.create_stop(db, route_id, payload))
    except NotFound as problem:
        raise HTTPException(status.HTTP_404_NOT_FOUND, problem.detail)
    except Conflict as problem:
        raise HTTPException(status.HTTP_409_CONFLICT, problem.detail)
