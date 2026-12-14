from __future__ import annotations

from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Feedback, Incident, IncidentStatus
from app.schemas.incident import IncidentCreate, IncidentUpdate
from app.services.route_service import NotFound


def list_incidents(
    db: Session,
    status: IncidentStatus | None = None,
    route_id: int | None = None,
) -> list[Incident]:
    stmt = select(Incident).order_by(Incident.last_reported_at.desc())
    if status is not None:
        stmt = stmt.where(Incident.status == status)
    if route_id is not None:
        stmt = stmt.where(Incident.route_id == route_id)
    return list(db.execute(stmt).scalars().all())


def get_incident(db: Session, incident_id: int) -> Incident:
    inc = db.get(Incident, incident_id)
    if inc is None:
        raise NotFound(f"Incident {incident_id} not found")
    return inc


def update_incident(db: Session, incident_id: int, payload: IncidentUpdate) -> Incident:
    inc = get_incident(db, incident_id)
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(inc, field, val)
    db.commit()
    db.refresh(inc)
    return inc


def auto_group_feedback_into_incident(db: Session, feedback: Feedback) -> Incident | None:
    """Group similar complaints into an incident or create a new incident.

    Checks:
    - Route ID matching
    - Feedback submitted within a 12-hour window
    - Same category (e.g. crowding, delay, route_stop)
    - Checks for information conflicts (e.g. references to old notice/timetable)
    """
    if feedback.overall_rating > 2:
        return None  # Not a complaint

    window_start = feedback.submitted_at - timedelta(hours=12)
    existing_incident = (
        db.execute(
            select(Incident)
            .where(
                Incident.route_id == feedback.route_id,
                Incident.category == feedback.category.value,
                Incident.last_reported_at >= window_start,
                Incident.status.in_([IncidentStatus.NEW, IncidentStatus.ACKNOWLEDGED, IncidentStatus.INVESTIGATING]),
            )
            .order_by(Incident.last_reported_at.desc())
            .limit(1)
        )
        .scalar_one_or_none()
    )

    is_conflict = False
    conflict_note = None
    if feedback.comment:
        c_lower = feedback.comment.lower()
        if any(term in c_lower for term in ("old notice", "timetable board", "was told", "posted time", "schedule board")):
            is_conflict = True
            conflict_note = f"Passenger reported mismatch: '{feedback.comment}'"

    if existing_incident:
        existing_incident.report_count += 1
        existing_incident.last_reported_at = feedback.submitted_at
        if feedback.severity.value in ("high", "critical"):
            existing_incident.severity = feedback.severity.value
        if is_conflict:
            existing_incident.is_conflict = True
            if conflict_note:
                existing_incident.conflict_details = (
                    f"{existing_incident.conflict_details or ''}\n{conflict_note}".strip()
                )
        feedback.incident_id = existing_incident.id
        db.commit()
        return existing_incident
    else:
        new_inc = Incident(
            route_id=feedback.route_id,
            stop_name=None,
            title=f"Recurring {feedback.category.label} issues on Route",
            category=feedback.category.value,
            severity=feedback.severity.value,
            status=IncidentStatus.NEW,
            report_count=1,
            first_reported_at=feedback.submitted_at,
            last_reported_at=feedback.submitted_at,
            is_conflict=is_conflict,
            conflict_details=conflict_note,
        )
        db.add(new_inc)
        db.flush()
        feedback.incident_id = new_inc.id
        db.commit()
        return new_inc
