"""Feedback creation logic, shared by the API and the seed script.

Both paths go through build_feedback so a seeded row and a row submitted
through the form are built by exactly the same rules.
"""

from datetime import datetime

from sqlalchemy.orm import Session

from app.ai.classifier import classify_comment
from app.analytics.severity import derive_severity
from app.core.logging import get_logger
from app.models import Bus, Feedback, Route, Trip
from app.models.feedback import ClassificationSource, DataSource, FeedbackCategory, Severity
from app.schemas.feedback import FeedbackCreate

logger = get_logger(__name__)


class ValidationProblem(Exception):
    """Raised when a referenced row does not exist or does not line up."""

    def __init__(self, detail: str):
        self.detail = detail
        super().__init__(detail)


def resolve_category(
    payload_category: FeedbackCategory | None, comment: str | None
) -> tuple[FeedbackCategory, ClassificationSource]:
    """Use the supplied category if there is one, otherwise classify the comment.

    Classification never raises - classify_comment falls back to keyword rules
    and then to "Other", so a failing model cannot block a submission.
    """
    if payload_category is not None:
        return payload_category, ClassificationSource.MANUAL

    try:
        result = classify_comment(comment)
        return result.category, result.source
    except Exception:
        logger.exception("Classification failed unexpectedly - defaulting to Other")
        return FeedbackCategory.OTHER, ClassificationSource.RULES


def validate_references(db: Session, payload: FeedbackCreate) -> None:
    """Check the foreign keys exist, and that a supplied trip belongs to the route."""
    route = db.get(Route, payload.route_id)
    if route is None:
        raise ValidationProblem(f"route {payload.route_id} does not exist")

    if payload.trip_id is not None:
        trip = db.get(Trip, payload.trip_id)
        if trip is None:
            raise ValidationProblem(f"trip {payload.trip_id} does not exist")
        if trip.route_id != payload.route_id:
            raise ValidationProblem(
                f"trip {payload.trip_id} belongs to route {trip.route_id}, "
                f"not route {payload.route_id}"
            )

    if payload.bus_id is not None and db.get(Bus, payload.bus_id) is None:
        raise ValidationProblem(f"bus {payload.bus_id} does not exist")


def build_feedback(
    payload: FeedbackCreate,
    data_source: DataSource = DataSource.USER_SUBMITTED,
) -> Feedback:
    """Turn a validated payload into a Feedback row, filling category and severity."""
    ratings = {
        "overall_rating": payload.overall_rating,
        "punctuality_rating": payload.punctuality_rating,
        "cleanliness_rating": payload.cleanliness_rating,
        "crowding_rating": payload.crowding_rating,
        "driver_behavior_rating": payload.driver_behavior_rating,
    }

    category, classified_by = resolve_category(payload.category, payload.comment)
    severity = payload.severity if payload.severity is not None else derive_severity(ratings)

    return Feedback(
        route_id=payload.route_id,
        trip_id=payload.trip_id,
        bus_id=payload.bus_id,
        **ratings,
        category=category,
        severity=severity,
        comment=payload.comment,
        classified_by=classified_by,
        data_source=data_source,
        submitted_at=payload.submitted_at or datetime.now(),
    )


def create_feedback(
    db: Session,
    payload: FeedbackCreate,
    data_source: DataSource = DataSource.USER_SUBMITTED,
) -> Feedback:
    validate_references(db, payload)
    feedback = build_feedback(payload, data_source=data_source)
    db.add(feedback)
    db.commit()
    db.refresh(feedback)

    try:
        from app.services.incident_service import auto_group_feedback_into_incident
        auto_group_feedback_into_incident(db, feedback)
    except Exception:
        logger.exception("Failed to auto-group feedback into incident")

    return feedback


def apply_severity_if_ratings_changed(feedback: Feedback, explicit_severity: Severity | None) -> None:
    """After a PUT changes ratings, recompute severity unless one was supplied."""
    if explicit_severity is not None:
        feedback.severity = explicit_severity
        return
    feedback.severity = derive_severity(
        {
            "overall_rating": feedback.overall_rating,
            "punctuality_rating": feedback.punctuality_rating,
            "cleanliness_rating": feedback.cleanliness_rating,
            "crowding_rating": feedback.crowding_rating,
            "driver_behavior_rating": feedback.driver_behavior_rating,
        }
    )
