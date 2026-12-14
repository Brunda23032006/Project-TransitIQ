from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.incident import IncidentStatus
from app.schemas.incident import IncidentRead, IncidentUpdate
from app.services import incident_service
from app.services.route_service import NotFound

router = APIRouter(prefix="/incidents", tags=["Incidents & Conflicts"])


@router.get("", response_model=list[IncidentRead], summary="List all grouped incidents and information conflicts")
def list_incidents(
    status: IncidentStatus | None = Query(default=None),
    route_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
):
    return incident_service.list_incidents(db, status=status, route_id=route_id)


@router.get("/{incident_id}", response_model=IncidentRead, summary="Get one incident by ID")
def get_incident(incident_id: int, db: Session = Depends(get_db)):
    try:
        return incident_service.get_incident(db, incident_id)
    except NotFound as e:
        raise HTTPException(status.HTTP_404_NOT_FOUND, e.detail)


@router.put("/{incident_id}", response_model=IncidentRead, summary="Update incident status or resolution notes")
def update_incident(incident_id: int, payload: IncidentUpdate, db: Session = Depends(get_db)):
    try:
        return incident_service.update_incident(db, incident_id, payload)
    except NotFound as e:
        raise HTTPException(status.HTTP_404_NOT_FOUND, e.detail)
