from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analytics import overview as complaint_analysis
from app.analytics import rankings, severity, time_analysis, trends
from app.analytics.deterioration import (
    DEFAULT_COMPARISON_DAYS,
    DETERIORATION_PCT_THRESHOLD,
    IMPROVEMENT_PCT_THRESHOLD,
    MIN_FEEDBACK_PER_PERIOD,
    TrendStatus,
    compare_periods,
    deteriorating_route_ids,
)
from app.analytics.overview import load_feedback, load_route_lookup
from app.db.database import get_db
from app.models import Route
from app.models.feedback import FeedbackCategory, Severity
from app.schemas.analytics import (
    CategoryCount,
    ComplaintSummary,
    MethodologyResponse,
    OverviewResponse,
    PeriodComparison,
    RatingSummary,
    RouteAnalyticsRow,
    RouteRanking,
    RouteSummary,
    SeverityCount,
    TimeSlotStat,
    TrendResponse,
)

router = APIRouter(prefix="/analytics", tags=["Analytics"])

TREND_PERIOD_HELP = "One of: " + ", ".join(trends.TREND_PERIODS)


class AnalyticsFilters:
    """Shared query parameters for every analytics endpoint."""

    def __init__(
        self,
        route_id: int | None = Query(default=None, description="Restrict to one route"),
        start_date: datetime | None = Query(default=None, description="submitted_at >= this"),
        end_date: datetime | None = Query(default=None, description="submitted_at <= this"),
        category: FeedbackCategory | None = Query(default=None),
        severity: Severity | None = Query(default=None),
    ):
        self.route_id = route_id
        self.start_date = start_date
        self.end_date = end_date
        self.category = category
        self.severity = severity

    def load(self, db: Session):
        return load_feedback(
            db,
            route_id=self.route_id,
            start_date=self.start_date,
            end_date=self.end_date,
            category=self.category,
            severity=self.severity,
        )


@router.get(
    "/overview",
    response_model=OverviewResponse,
    summary="Dashboard headline numbers",
    description=(
        "Everything the main dashboard needs in one call: rating averages, "
        "complaint counts, category and severity distributions, per-slot "
        "metrics and the generated insight sentences."
    ),
)
def overview(db: Session = Depends(get_db), filters: AnalyticsFilters = Depends()):
    frame = filters.load(db)
    lookup = load_route_lookup(db)
    now = datetime.now()

    total_routes = db.execute(select(func.count()).select_from(Route)).scalar_one()
    active_routes = db.execute(
        select(func.count()).select_from(Route).where(Route.active.is_(True))
    ).scalar_one()

    return OverviewResponse(
        ratings=RatingSummary(**complaint_analysis.rating_summary(frame)),
        complaints=ComplaintSummary(**complaint_analysis.complaint_summary(frame, now=now)),
        active_routes=active_routes,
        total_routes=total_routes,
        deteriorating_routes=len(deteriorating_route_ids(frame, now=now)),
        categories=[CategoryCount(**row) for row in complaint_analysis.category_breakdown(frame)],
        severities=[SeverityCount(**row) for row in severity.severity_breakdown(frame)],
        time_slots=[TimeSlotStat(**row) for row in time_analysis.time_slot_breakdown(frame)],
        insights=complaint_analysis.network_insights(frame, lookup, now=now),
        generated_at=now,
    )


@router.get(
    "/routes",
    response_model=list[RouteAnalyticsRow],
    summary="One analytics row per route",
    description=(
        "The route comparison table, worst health score first. Routes with too "
        "little feedback for a reliable score (confident=false) are listed after "
        "the confidently scored ones, and routes with no feedback at all come "
        "last with null metrics rather than being hidden, so an admin can tell "
        "an unmeasured route from a healthy one."
    ),
)
def route_table(db: Session = Depends(get_db), filters: AnalyticsFilters = Depends()):
    frame = filters.load(db)
    lookup = load_route_lookup(db)
    now = datetime.now()

    rows: list[RouteAnalyticsRow] = []
    grouped = {int(rid): rf for rid, rf in frame.groupby("route_id")} if len(frame) else {}

    for route_id, info in lookup.items():
        route_frame = grouped.get(route_id)
        if route_frame is None or not len(route_frame):
            rows.append(
                RouteAnalyticsRow(
                    route_id=route_id,
                    route_number=info["route_number"],
                    route_name=info["route_name"],
                    active=info["active"],
                    feedback_count=0,
                    average_overall_rating=None,
                    complaint_count=0,
                    complaint_rate=0.0,
                    severe_count=0,
                    health_score=None,
                    confident=False,
                    trend_status=TrendStatus.INSUFFICIENT_DATA.value,
                    rating_change_pct=None,
                    top_issue=None,
                    worst_time_slot=None,
                )
            )
            continue

        health = rankings.route_health_score(route_frame, now=now)
        comparison = compare_periods(route_frame, now=now)
        issues = complaint_analysis.top_issues(route_frame, limit=1)
        worst = time_analysis.worst_time_slot(route_frame)
        complaints = int(route_frame["is_complaint"].sum())

        rows.append(
            RouteAnalyticsRow(
                route_id=route_id,
                route_number=info["route_number"],
                route_name=info["route_name"],
                active=info["active"],
                feedback_count=int(len(route_frame)),
                average_overall_rating=complaint_analysis.safe_mean(route_frame["overall_rating"]),
                complaint_count=complaints,
                complaint_rate=complaint_analysis.safe_rate(complaints, len(route_frame)),
                severe_count=int(route_frame["is_severe"].sum()),
                health_score=health["health_score"],
                confident=health["confident"],
                trend_status=comparison["status"],
                rating_change_pct=comparison["rating_change_pct"],
                top_issue=issues[0]["label"] if issues else None,
                worst_time_slot=worst["label"] if worst else None,
            )
        )

    # Worst first: an admin opens this table to find problems, not winners.
    # A route scored from a handful of entries cannot be acted on, so those
    # sort after the confidently scored ones; routes with no score come last.
    rows.sort(key=lambda row: (row.health_score is None, not row.confident, row.health_score))
    return rows


@router.get(
    "/routes/{route_id}",
    response_model=RouteSummary,
    summary="Full analytics for one route",
    description=(
        "Produces the case study example output for a single route: overall "
        "rating, top two issues, worst period, complaint count and trend."
    ),
)
def route_detail(
    route_id: int,
    db: Session = Depends(get_db),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    days: int = Query(default=DEFAULT_COMPARISON_DAYS, ge=1, le=365),
):
    route = db.get(Route, route_id)
    if route is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Route {route_id} not found")

    frame = load_feedback(db, route_id=route_id, start_date=start_date, end_date=end_date)
    now = datetime.now()
    worst = time_analysis.worst_time_slot(frame)

    return RouteSummary(
        route_id=route.id,
        route_number=route.route_number,
        route_name=route.route_name,
        ratings=RatingSummary(**complaint_analysis.rating_summary(frame)),
        complaints=ComplaintSummary(**complaint_analysis.complaint_summary(frame, now=now)),
        top_issues=[CategoryCount(**row) for row in complaint_analysis.top_issues(frame, limit=2)],
        worst_time_slot=TimeSlotStat(**worst) if worst else None,
        categories=[CategoryCount(**row) for row in complaint_analysis.category_breakdown(frame)],
        severities=[SeverityCount(**row) for row in severity.severity_breakdown(frame)],
        time_slots=[TimeSlotStat(**row) for row in time_analysis.time_slot_breakdown(frame)],
        health=rankings.route_health_score(frame, now=now, days=days),
        comparison=PeriodComparison(**compare_periods(frame, now=now, days=days)),
        insights=complaint_analysis.route_insights(
            frame, route.route_number, route_id=route.id, now=now, days=days
        ),
    )


@router.get(
    "/trends",
    response_model=TrendResponse,
    summary="Rating and complaint trend series",
    description="Resampled buckets with a moving average of the rating line.",
)
def trend_series(
    db: Session = Depends(get_db),
    filters: AnalyticsFilters = Depends(),
    period: str = Query(default="daily", description=TREND_PERIOD_HELP),
):
    if period not in trends.TREND_PERIODS:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Unsupported period {period}. Valid values: {list(trends.TREND_PERIODS)}",
        )
    frame = filters.load(db)
    return TrendResponse(
        period=period,
        route_id=filters.route_id,
        points=trends.trend_series(frame, period=period),
    )


@router.get("/complaints", response_model=ComplaintSummary, summary="Complaint counts")
def complaint_counts(db: Session = Depends(get_db), filters: AnalyticsFilters = Depends()):
    frame = filters.load(db)
    return ComplaintSummary(**complaint_analysis.complaint_summary(frame, now=datetime.now()))


@router.get("/time-slots", response_model=list[TimeSlotStat], summary="Metrics per time slot")
def time_slots(db: Session = Depends(get_db), filters: AnalyticsFilters = Depends()):
    frame = filters.load(db)
    return [TimeSlotStat(**row) for row in time_analysis.time_slot_breakdown(frame)]


@router.get("/severity", response_model=list[SeverityCount], summary="Severity distribution")
def severity_distribution(db: Session = Depends(get_db), filters: AnalyticsFilters = Depends()):
    frame = filters.load(db)
    return [SeverityCount(**row) for row in severity.severity_breakdown(frame)]


@router.get("/categories", response_model=list[CategoryCount], summary="Category distribution")
def category_distribution(
    db: Session = Depends(get_db),
    filters: AnalyticsFilters = Depends(),
    complaints_only: bool = Query(
        default=True, description="Count complaints only rather than all feedback"
    ),
):
    frame = filters.load(db)
    return [
        CategoryCount(**row)
        for row in complaint_analysis.category_breakdown(frame, complaints_only=complaints_only)
    ]


@router.get(
    "/rankings",
    response_model=list[RouteRanking],
    summary="Route Health Score ranking",
    description=(
        "Best route first. Each row carries the raw values, the normalised "
        "components and their weighted contributions, so the score can be "
        "taken apart rather than taken on trust."
    ),
)
def route_rankings(
    db: Session = Depends(get_db),
    filters: AnalyticsFilters = Depends(),
    days: int = Query(default=DEFAULT_COMPARISON_DAYS, ge=1, le=365),
):
    frame = filters.load(db)
    lookup = load_route_lookup(db)
    return rankings.rank_routes(frame, lookup, now=datetime.now(), days=days)


@router.get(
    "/methodology",
    response_model=MethodologyResponse,
    summary="The formulas and thresholds the engine uses",
    description=(
        "Returned so the dashboard can show its own working instead of asking "
        "users to trust the numbers."
    ),
)
def methodology():
    return MethodologyResponse(
        health_score_weights=dict(rankings.HEALTH_SCORE_WEIGHTS),
        deterioration_threshold_pct=DETERIORATION_PCT_THRESHOLD,
        improvement_threshold_pct=IMPROVEMENT_PCT_THRESHOLD,
        min_feedback_per_period=MIN_FEEDBACK_PER_PERIOD,
        min_feedback_for_confident_score=rankings.MIN_FEEDBACK_FOR_CONFIDENT_SCORE,
        trend_saturation_pct=rankings.TREND_SATURATION_PCT,
        low_rating_threshold=severity.LOW_RATING_THRESHOLD,
        time_slots=[slot.as_dict() for slot in time_analysis.TIME_SLOTS],
        severity_rule=severity.SEVERITY_RULE_DESCRIPTION,
    )
