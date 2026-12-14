"""Analytics engine: aggregation, ranking, deterioration, time slots, empty data."""

from datetime import datetime, timedelta

import pytest

from app.analytics import deterioration, overview, rankings, severity, time_analysis, trends
from app.analytics.overview import empty_feedback_frame, load_feedback, load_route_lookup
from app.analytics.rankings import HEALTH_SCORE_WEIGHTS
from app.analytics.time_analysis import TIME_SLOTS, slot_for_hour
from app.models import FeedbackCategory, Route
from tests.conftest import make_feedback


# ---------------------------------------------------------------------------
# Empty dataset safety
# ---------------------------------------------------------------------------


def test_every_aggregation_survives_an_empty_dataset():
    frame = empty_feedback_frame()

    assert overview.rating_summary(frame)["average_overall_rating"] is None
    assert overview.complaint_summary(frame)["complaint_rate"] == 0.0
    assert time_analysis.worst_time_slot(frame) is None
    assert overview.top_issues(frame) == []
    assert trends.trend_series(frame, "daily") == []
    assert deterioration.compare_periods(frame)["status"] == "insufficient_data"
    assert rankings.route_health_score(frame)["health_score"] is None

    # Distributions still list every category and severity, at zero.
    assert len(overview.category_breakdown(frame)) == 6
    assert len(severity.severity_breakdown(frame)) == 4
    assert len(time_analysis.time_slot_breakdown(frame)) == len(TIME_SLOTS)


def test_analytics_endpoints_work_with_no_data(client):
    overview = client.get("/analytics/overview")
    assert overview.status_code == 200
    body = overview.json()
    assert body["complaints"]["total_feedback"] == 0
    assert body["ratings"]["average_overall_rating"] is None
    assert body["insights"] == []

    for path in ("/analytics/complaints", "/analytics/time-slots", "/analytics/severity",
                 "/analytics/categories", "/analytics/rankings", "/analytics/routes"):
        assert client.get(path).status_code == 200, path

    trend = client.get("/analytics/trends", params={"period": "daily"})
    assert trend.status_code == 200
    assert trend.json()["points"] == []


# ---------------------------------------------------------------------------
# Time slots
# ---------------------------------------------------------------------------


def test_time_slots_cover_all_24_hours_exactly_once():
    for hour in range(24):
        matches = [slot for slot in TIME_SLOTS if slot.contains(hour)]
        assert len(matches) == 1, f"hour {hour} matched {len(matches)} slots"


def test_overnight_slot_wraps_midnight():
    overnight = slot_for_hour(23)
    assert overnight.key == "22_06"
    assert slot_for_hour(3).key == "22_06"
    assert slot_for_hour(5).key == "22_06"
    assert slot_for_hour(6).key != "22_06"


def test_worst_slot_uses_rate_not_raw_count(db_session, seeded_route):
    """A busy slot must not be flagged just for being busy."""
    route = seeded_route["route"]
    today = datetime.now().replace(minute=0, second=0, microsecond=0)

    # Morning: 40 rows, 12 complaints -> 30%.
    morning = today.replace(hour=9)
    for index in range(40):
        good = index >= 12
        db_session.add(
            make_feedback(
                route.id,
                (4, 4, 4, 4, 4) if good else (1, 1, 1, 1, 1),
                morning - timedelta(days=index % 5),
            )
        )
    # Evening: 10 rows, 8 complaints -> 80%, but fewer complaints in absolute terms.
    evening = today.replace(hour=17)
    for index in range(10):
        good = index >= 8
        db_session.add(
            make_feedback(
                route.id,
                (4, 4, 4, 4, 4) if good else (1, 1, 1, 1, 1),
                evening - timedelta(days=index % 5),
            )
        )
    db_session.commit()

    frame = load_feedback(db_session)
    worst = time_analysis.worst_time_slot(frame)
    assert worst["time_slot"] == "16_19"
    assert worst["complaint_rate"] > 0.7
    # The morning slot genuinely has more complaints, and still does not win.
    morning_stats = next(r for r in time_analysis.time_slot_breakdown(frame) if r["time_slot"] == "08_10")
    assert morning_stats["complaint_count"] > worst["complaint_count"]


def test_worst_slot_ignores_slots_below_the_sample_floor(db_session, seeded_route):
    route = seeded_route["route"]
    today = datetime.now().replace(minute=0, second=0, microsecond=0)

    # Two complaints at 3am - a 100% rate on a sample far too small to trust.
    for index in range(2):
        db_session.add(make_feedback(route.id, (1, 1, 1, 1, 1), today.replace(hour=3) - timedelta(days=index)))
    # A real signal at 5pm.
    for index in range(20):
        db_session.add(
            make_feedback(
                route.id,
                (1, 1, 1, 1, 1) if index < 10 else (5, 5, 5, 5, 5),
                today.replace(hour=17) - timedelta(days=index % 6),
            )
        )
    db_session.commit()

    worst = time_analysis.worst_time_slot(load_feedback(db_session))
    assert worst["time_slot"] == "16_19"


# ---------------------------------------------------------------------------
# Categories and severity
# ---------------------------------------------------------------------------


def test_category_aggregation_counts_complaints_only_by_default(db_session, seeded_route):
    route = seeded_route["route"]
    now = datetime.now()
    # 3 crowding complaints.
    for index in range(3):
        db_session.add(
            make_feedback(route.id, (1, 1, 1, 1, 1), now - timedelta(days=index),
                          category=FeedbackCategory.CROWDING)
        )
    # 5 happy rows also tagged crowding - not complaints.
    for index in range(5):
        db_session.add(
            make_feedback(route.id, (5, 5, 5, 5, 5), now - timedelta(days=index),
                          category=FeedbackCategory.CROWDING)
        )
    db_session.commit()

    frame = load_feedback(db_session)
    complaints_only = {row["category"]: row["count"] for row in overview.category_breakdown(frame)}
    assert complaints_only["crowding"] == 3

    everything = {
        row["category"]: row["count"]
        for row in overview.category_breakdown(frame, complaints_only=False)
    }
    assert everything["crowding"] == 8


def test_top_issues_excludes_other(db_session, seeded_route):
    route = seeded_route["route"]
    now = datetime.now()
    for index in range(10):
        db_session.add(make_feedback(route.id, (1, 1, 1, 1, 1), now - timedelta(days=index),
                                     category=FeedbackCategory.OTHER))
    for index in range(4):
        db_session.add(make_feedback(route.id, (1, 1, 1, 1, 1), now - timedelta(days=index),
                                     category=FeedbackCategory.CROWDING))
    db_session.commit()

    issues = overview.top_issues(load_feedback(db_session), limit=2)
    assert [issue["category"] for issue in issues] == ["crowding"]


# ---------------------------------------------------------------------------
# Deterioration
# ---------------------------------------------------------------------------


def test_deterioration_is_detected(db_session, deteriorating_route):
    frame = load_feedback(db_session, route_id=deteriorating_route.id)
    comparison = deterioration.compare_periods(frame, now=datetime.now(), days=30)

    assert comparison["status"] == "deteriorating"
    assert comparison["rating_change_pct"] == pytest.approx(-50.0, abs=1.0)
    assert comparison["has_enough_data"] is True
    assert comparison["current"]["overall_rating"] == pytest.approx(2.0, abs=0.01)
    assert comparison["previous"]["overall_rating"] == pytest.approx(4.0, abs=0.01)


def test_thin_data_is_labelled_insufficient_not_deteriorating(db_session, seeded_route):
    """Two bad reviews must not be enough to condemn a route."""
    route = seeded_route["route"]
    now = datetime.now()
    db_session.add(make_feedback(route.id, (5, 5, 5, 5, 5), now - timedelta(days=40)))
    db_session.add(make_feedback(route.id, (1, 1, 1, 1, 1), now - timedelta(days=2)))
    db_session.commit()

    comparison = deterioration.compare_periods(load_feedback(db_session), now=now, days=30)
    assert comparison["status"] == "insufficient_data"
    assert comparison["has_enough_data"] is False


@pytest.mark.parametrize(
    "change_pct,expected",
    [(-40.0, "deteriorating"), (-10.0, "deteriorating"), (-9.9, "stable"),
     (0.0, "stable"), (9.9, "stable"), (10.0, "improving"), (35.0, "improving")],
)
def test_trend_thresholds(change_pct, expected):
    assert deterioration.classify_trend(change_pct, enough_data=True).value == expected


# ---------------------------------------------------------------------------
# Route ranking
# ---------------------------------------------------------------------------


def test_health_score_weights_sum_to_one():
    assert sum(HEALTH_SCORE_WEIGHTS.values()) == pytest.approx(1.0)


def test_perfect_route_scores_near_100(db_session, seeded_route):
    route = seeded_route["route"]
    now = datetime.now()
    for index in range(40):
        db_session.add(make_feedback(route.id, (5, 5, 5, 5, 5), now - timedelta(days=index)))
    db_session.commit()

    result = rankings.route_health_score(load_feedback(db_session), now=now)
    # Trend sits at the neutral 0.5 when the rating is flat, which costs 5 points.
    assert result["health_score"] == pytest.approx(95.0, abs=0.5)
    assert result["confident"] is True


def test_worst_route_scores_near_zero(db_session, seeded_route):
    route = seeded_route["route"]
    now = datetime.now()
    for index in range(40):
        db_session.add(make_feedback(route.id, (1, 1, 1, 1, 1), now - timedelta(days=index)))
    db_session.commit()

    result = rankings.route_health_score(load_feedback(db_session), now=now)
    assert result["health_score"] == pytest.approx(5.0, abs=0.5)


def test_score_components_reconstruct_the_score(db_session, deteriorating_route):
    """The published breakdown must actually add up to the published score."""
    result = rankings.route_health_score(
        load_feedback(db_session, route_id=deteriorating_route.id), now=datetime.now()
    )
    contributions = result["components"]["weighted_contribution"]
    assert sum(contributions.values()) * 100 == pytest.approx(result["health_score"], abs=0.1)

    for name, weight in HEALTH_SCORE_WEIGHTS.items():
        normalised = result["components"]["normalised"][name]
        assert contributions[name] == pytest.approx(weight * normalised, abs=0.0001)


def test_low_volume_route_is_flagged_not_confident(db_session, seeded_route):
    route = seeded_route["route"]
    now = datetime.now()
    for index in range(4):
        db_session.add(make_feedback(route.id, (5, 5, 5, 5, 5), now - timedelta(days=index)))
    db_session.commit()

    result = rankings.route_health_score(load_feedback(db_session), now=now)
    assert result["confident"] is False
    assert "feedback entries" in result["reason"]


def test_ranking_orders_best_first_and_keeps_unmeasured_routes(db_session, seeded_route):
    good = seeded_route["route"]
    bad = Route(route_number="13", route_name="Bad", origin="X", destination="Y", active=True)
    unmeasured = Route(route_number="14", route_name="Quiet", origin="X", destination="Y", active=True)
    db_session.add_all([bad, unmeasured])
    db_session.commit()

    now = datetime.now()
    for index in range(20):
        db_session.add(make_feedback(good.id, (5, 5, 5, 5, 5), now - timedelta(days=index)))
        db_session.add(make_feedback(bad.id, (1, 1, 1, 1, 1), now - timedelta(days=index)))
    db_session.commit()

    ranked = rankings.rank_routes(load_feedback(db_session), load_route_lookup(db_session), now=now)

    assert ranked[0]["route_id"] == good.id
    assert ranked[1]["route_id"] == bad.id
    assert [row["rank"] for row in ranked] == [1, 2, 3]
    # The route with no feedback is still listed, with a null score.
    assert ranked[2]["route_id"] == unmeasured.id
    assert ranked[2]["health_score"] is None


# ---------------------------------------------------------------------------
# Trends and insights
# ---------------------------------------------------------------------------


def test_trend_series_buckets_and_moving_average(db_session, deteriorating_route):
    frame = load_feedback(db_session, route_id=deteriorating_route.id)
    points = trends.trend_series(frame, "daily")

    assert len(points) > 0
    assert all(point["period_start"] is not None for point in points)

    # The fixture leaves a gap between its two blocks of feedback. Daily
    # resampling creates empty buckets there, and a bucket with no feedback
    # correctly has no rating and no moving average.
    with_feedback = [point for point in points if point["feedback_count"] > 0]
    assert len(with_feedback) > 0
    assert all(point["rating_moving_average"] is not None for point in with_feedback)
    assert all(point["average_overall_rating"] is not None for point in with_feedback)
    assert any(point["feedback_count"] == 0 for point in points)

    weekly = trends.trend_series(frame, "weekly")
    assert len(weekly) < len(points)


def test_unsupported_trend_period_is_rejected(client):
    assert client.get("/analytics/trends", params={"period": "hourly"}).status_code == 400


def test_insights_are_generated_from_real_numbers(client, deteriorating_route):
    body = client.get(f"/analytics/routes/{deteriorating_route.id}").json()
    texts = [insight["text"] for insight in body["insights"]]

    assert any("fell" in text for text in texts)
    decline = next(i for i in body["insights"] if i["key"] == "rating_decline")
    # The sentence must quote the same number the comparison reports.
    assert f"{abs(body['comparison']['rating_change_pct']):.1f}%" in decline["text"]


def test_methodology_endpoint_publishes_the_formula(client):
    body = client.get("/analytics/methodology").json()
    assert sum(body["health_score_weights"].values()) == pytest.approx(1.0)
    assert body["deterioration_threshold_pct"] == -10.0
    assert body["low_rating_threshold"] == 2
    assert len(body["time_slots"]) == len(TIME_SLOTS)


def test_route_detail_matches_the_case_study_shape(client, deteriorating_route):
    body = client.get(f"/analytics/routes/{deteriorating_route.id}").json()

    assert body["ratings"]["average_overall_rating"] is not None
    assert body["complaints"]["total_complaints"] > 0
    assert len(body["top_issues"]) >= 1
    assert body["worst_time_slot"] is not None
    assert body["comparison"]["status"] == "deteriorating"
    assert body["health"]["health_score"] is not None


def test_route_table_puts_low_sample_routes_after_confident_ones(client, db_session, seeded_route):
    """One bad review must not make a route the network's worst."""
    good = seeded_route["route"]
    thin = Route(route_number="15", route_name="Thin", origin="X", destination="Y", active=True)
    db_session.add(thin)
    db_session.commit()

    now = datetime.now()
    for index in range(20):
        db_session.add(make_feedback(good.id, (3, 3, 3, 3, 3), now - timedelta(days=index)))
    db_session.add(make_feedback(thin.id, (1, 1, 1, 1, 1), now))
    db_session.commit()

    rows = client.get("/analytics/routes").json()
    assert [row["route_number"] for row in rows] == ["42", "15"]
    assert rows[0]["confident"] is True
    assert rows[1]["confident"] is False
    assert rows[1]["health_score"] < rows[0]["health_score"]


def test_thin_data_publishes_no_headline_change(db_session, seeded_route):
    """rating_change_pct must be null when the sample floor is not met."""
    route = seeded_route["route"]
    now = datetime.now()
    for index in range(3):
        db_session.add(make_feedback(route.id, (5, 5, 5, 5, 5), now - timedelta(days=40 + index)))
        db_session.add(make_feedback(route.id, (1, 1, 1, 1, 1), now - timedelta(days=1 + index)))
    db_session.commit()

    comparison = deterioration.compare_periods(load_feedback(db_session), now=now, days=30)
    assert comparison["status"] == "insufficient_data"
    assert comparison["rating_change_pct"] is None
    # The working is still there for anyone who wants to inspect it.
    assert comparison["changes"]["overall_rating_change_pct"] is not None


def test_percentage_change_uses_unrounded_means(db_session, seeded_route):
    """A change computed from 2-dp rounded means can drift across the threshold."""
    route = seeded_route["route"]
    now = datetime.now()
    # previous mean = 3.3333.. (rounds to 3.33), current mean = 3.0
    # exact change = -10.0% (deteriorating); from rounded means it is -9.91% (stable).
    for index in range(4):
        db_session.add(make_feedback(route.id, (3, 3, 3, 3, 3), now - timedelta(days=40 + index)))
    for index in range(2):
        db_session.add(make_feedback(route.id, (4, 4, 4, 4, 4), now - timedelta(days=45 + index)))
    for index in range(6):
        db_session.add(make_feedback(route.id, (3, 3, 3, 3, 3), now - timedelta(days=1 + index)))
    db_session.commit()

    comparison = deterioration.compare_periods(load_feedback(db_session), now=now, days=30)
    assert comparison["rating_change_pct"] == pytest.approx(-10.0, abs=0.01)
    assert comparison["status"] == "deteriorating"
