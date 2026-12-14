from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import Integer, cast, func, or_, select
from sqlalchemy.orm import Session

from app.ai.classifier import classifier_status, classify_comment
from app.analytics.time_analysis import SLOT_BY_KEY, slot_for_hour
from app.core.config import settings
from app.db.database import get_db
from app.models import Feedback, Route
from app.models.feedback import (
    CATEGORY_LABELS,
    COMPLAINT_SEVERITIES,
    DataSource,
    FeedbackCategory,
    Severity,
)
from app.routers import require_admin
from app.schemas import Message, Page
from app.schemas.feedback import (
    AIStatus,
    ClassificationRead,
    ClassifyRequest,
    FeedbackCreate,
    FeedbackDetail,
    FeedbackRead,
    FeedbackUpdate,
)
from app.services.feedback_service import (
    ValidationProblem,
    apply_severity_if_ratings_changed,
    create_feedback,
    resolve_category,
)

router = APIRouter(prefix="/feedback", tags=["Feedback"])
# Comment classification lives with feedback: it exists to label submissions.
ai_router = APIRouter(prefix="/ai", tags=["AI"])


def get_feedback_or_404(db: Session, feedback_id: int) -> Feedback:
    row = db.get(Feedback, feedback_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Feedback {feedback_id} not found")
    return row


def to_detail(row: Feedback, route_number: str | None, route_name: str | None) -> FeedbackDetail:
    slot = slot_for_hour(row.submitted_at.hour)
    return FeedbackDetail(
        id=row.id,
        route_id=row.route_id,
        trip_id=row.trip_id,
        bus_id=row.bus_id,
        overall_rating=row.overall_rating,
        punctuality_rating=row.punctuality_rating,
        cleanliness_rating=row.cleanliness_rating,
        crowding_rating=row.crowding_rating,
        driver_behavior_rating=row.driver_behavior_rating,
        comment=row.comment,
        category=row.category,
        severity=row.severity,
        classified_by=row.classified_by,
        data_source=row.data_source,
        submitted_at=row.submitted_at,
        route_number=route_number,
        route_name=route_name,
        is_complaint=row.severity in COMPLAINT_SEVERITIES,
        time_slot=slot.key,
        time_slot_label=slot.label,
    )


@router.get(
    "",
    response_model=Page[FeedbackDetail],
    summary="List feedback with filters",
    description=(
        "Powers the Complaint Explorer. All filters combine with AND. "
        "Use complaints_only=true to exclude feedback that does not meet the "
        "complaint threshold (severity above low)."
    ),
)
def list_feedback(
    db: Session = Depends(get_db),
    route_id: int | None = Query(default=None),
    trip_id: int | None = Query(default=None),
    category: FeedbackCategory | None = Query(default=None),
    severity: Severity | None = Query(default=None),
    time_slot: str | None = Query(default=None, description="Time slot key, e.g. 16_19"),
    complaints_only: bool = Query(default=False),
    search: str | None = Query(default=None, description="Substring match on the comment"),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    limit: int = Query(default=settings.DEFAULT_PAGE_SIZE, ge=1, le=settings.MAX_PAGE_SIZE),
    offset: int = Query(default=0, ge=0),
):
    conditions = []
    if route_id is not None:
        conditions.append(Feedback.route_id == route_id)
    if trip_id is not None:
        conditions.append(Feedback.trip_id == trip_id)
    if category is not None:
        conditions.append(Feedback.category == category)
    if severity is not None:
        conditions.append(Feedback.severity == severity)
    if complaints_only:
        conditions.append(Feedback.severity.in_(list(COMPLAINT_SEVERITIES)))
    if search:
        conditions.append(Feedback.comment.ilike(f"%{search}%"))
    if start_date is not None:
        conditions.append(Feedback.submitted_at >= start_date)
    if end_date is not None:
        conditions.append(Feedback.submitted_at <= end_date)

    if time_slot is not None:
        slot = SLOT_BY_KEY.get(time_slot)
        if slot is None:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                f"Unknown time_slot {time_slot}. Valid keys: {sorted(SLOT_BY_KEY)}",
            )
        # Extracting the hour differs between SQLite and Postgres.
        if settings.is_sqlite:
            hour_col = cast(func.strftime("%H", Feedback.submitted_at), Integer)
        else:
            hour_col = func.extract("hour", Feedback.submitted_at)
        if slot.wraps_midnight:
            conditions.append(or_(hour_col >= slot.start_hour, hour_col < slot.end_hour))
        else:
            conditions.append(hour_col >= slot.start_hour)
            conditions.append(hour_col < slot.end_hour)

    stmt = select(Feedback, Route.route_number, Route.route_name).join(
        Route, Route.id == Feedback.route_id
    )
    count_stmt = select(func.count()).select_from(Feedback)
    for condition in conditions:
        stmt = stmt.where(condition)
        count_stmt = count_stmt.where(condition)

    total = db.execute(count_stmt).scalar_one()
    rows = db.execute(
        stmt.order_by(Feedback.submitted_at.desc()).limit(limit).offset(offset)
    ).all()

    items = [to_detail(row[0], row[1], row[2]) for row in rows]
    return Page[FeedbackDetail].build(items, total, limit, offset)


@router.get("/{feedback_id}", response_model=FeedbackDetail, summary="Get one feedback entry")
def get_feedback(feedback_id: int, db: Session = Depends(get_db)):
    row = get_feedback_or_404(db, feedback_id)
    route = db.get(Route, row.route_id)
    return to_detail(row, route.route_number if route else None, route.route_name if route else None)


@router.post(
    "",
    response_model=FeedbackRead,
    status_code=status.HTTP_201_CREATED,
    summary="Submit feedback",
    description=(
        "Category is predicted from the comment when it is not supplied, and "
        "severity is derived from the five ratings when it is not supplied. "
        "Supplying either value overrides the automatic one. Classification "
        "failure never blocks the submission."
    ),
)
def submit_feedback(payload: FeedbackCreate, db: Session = Depends(get_db)):
    try:
        row = create_feedback(db, payload, data_source=DataSource.USER_SUBMITTED)
    except ValidationProblem as problem:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, problem.detail)
    return FeedbackRead.model_validate(row)


@router.put("/{feedback_id}", response_model=FeedbackRead, summary="Update feedback")
def update_feedback(feedback_id: int, payload: FeedbackUpdate, db: Session = Depends(get_db)):
    row = get_feedback_or_404(db, feedback_id)
    updates = payload.model_dump(exclude_unset=True)

    explicit_severity = updates.pop("severity", None)
    explicit_category = updates.pop("category", None)

    for field, value in updates.items():
        setattr(row, field, value)

    if explicit_category is not None:
        category, classified_by = resolve_category(explicit_category, row.comment)
        row.category = category
        row.classified_by = classified_by

    ratings_changed = any(field.endswith("_rating") for field in updates)
    if ratings_changed or explicit_severity is not None:
        apply_severity_if_ratings_changed(row, explicit_severity)

    db.commit()
    db.refresh(row)
    return FeedbackRead.model_validate(row)


@router.delete(
    "/{feedback_id}",
    response_model=Message,
    summary="Delete feedback",
    dependencies=[Depends(require_admin)],
)
def delete_feedback(feedback_id: int, db: Session = Depends(get_db)):
    row = get_feedback_or_404(db, feedback_id)
    db.delete(row)
    db.commit()
    return Message(detail=f"Feedback {feedback_id} deleted")


# ---------------------------------------------------------------------------
# /ai - optional comment classification
# ---------------------------------------------------------------------------


@ai_router.get(
    "/status",
    response_model=AIStatus,
    summary="Which classification strategy is currently active",
    description=(
        "active_strategy is 'model' when AI is enabled and the trained model "
        "loaded, otherwise 'keyword_rules'. The frontend uses this to label "
        "auto-filled categories honestly."
    ),
)
def ai_status():
    return AIStatus(**classifier_status())


@ai_router.post(
    "/classify",
    response_model=ClassificationRead,
    summary="Classify a comment without storing it",
    description=(
        "Used by the feedback form to preview the predicted category before "
        "submission. Returns the source of the prediction (model or rules) and "
        "the model confidence when one is available."
    ),
)
def classify(payload: ClassifyRequest):
    return ClassificationRead(**classify_comment(payload.comment).as_dict())


@ai_router.get(
    "/categories",
    response_model=dict[str, str],
    summary="Category keys and their display labels",
)
def categories():
    return {member.value: label for member, label in CATEGORY_LABELS.items()}
