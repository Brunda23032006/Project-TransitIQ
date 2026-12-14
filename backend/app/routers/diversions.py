from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.diversion import DiversionStatus
from app.schemas import Message
from app.schemas.diversion import DiversionCreate, DiversionRead, DiversionUpdate
from app.services import diversion_service
from app.services.route_service import NotFound

router = APIRouter(prefix="/diversions", tags=["Diversions"])


@router.get("", response_model=list[DiversionRead], summary="List all route diversions")
def list_diversions(
    route_id: int | None = Query(default=None),
    status: DiversionStatus | None = Query(default=None),
    db: Session = Depends(get_db),
):
    rows = diversion_service.list_diversions(db, route_id=route_id, status=status)
    result = []
    for d in rows:
        item = DiversionRead.model_validate(d)
        if d.route:
            item.route_number = d.route.route_number
            item.route_name = d.route.route_name
        result.append(item)
    return result


@router.get("/{diversion_id}", response_model=DiversionRead, summary="Get one diversion by ID")
def get_diversion(diversion_id: int, db: Session = Depends(get_db)):
    try:
        d = diversion_service.get_diversion(db, diversion_id)
        item = DiversionRead.model_validate(d)
        if d.route:
            item.route_number = d.route.route_number
            item.route_name = d.route.route_name
        return item
    except NotFound as e:
        raise HTTPException(status.HTTP_404_NOT_FOUND, e.detail)


@router.post("", response_model=DiversionRead, status_code=status.HTTP_201_CREATED, summary="Create a new diversion")
def create_diversion(payload: DiversionCreate, db: Session = Depends(get_db)):
    try:
        d = diversion_service.create_diversion(db, payload)
        item = DiversionRead.model_validate(d)
        if d.route:
            item.route_number = d.route.route_number
            item.route_name = d.route.route_name
        return item
    except NotFound as e:
        raise HTTPException(status.HTTP_404_NOT_FOUND, e.detail)


@router.put("/{diversion_id}", response_model=DiversionRead, summary="Update a diversion")
def update_diversion(diversion_id: int, payload: DiversionUpdate, db: Session = Depends(get_db)):
    try:
        d = diversion_service.update_diversion(db, diversion_id, payload)
        item = DiversionRead.model_validate(d)
        if d.route:
            item.route_number = d.route.route_number
            item.route_name = d.route.route_name
        return item
    except NotFound as e:
        raise HTTPException(status.HTTP_404_NOT_FOUND, e.detail)


@router.delete("/{diversion_id}", response_model=Message, summary="Delete a diversion")
def delete_diversion(diversion_id: int, db: Session = Depends(get_db)):
    try:
        diversion_service.delete_diversion(db, diversion_id)
        return Message(detail=f"Diversion {diversion_id} deleted")
    except NotFound as e:
        raise HTTPException(status.HTTP_404_NOT_FOUND, e.detail)
