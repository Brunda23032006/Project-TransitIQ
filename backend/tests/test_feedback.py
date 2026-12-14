"""Feedback: the severity rule, comment classification, and the submission API."""

from unittest.mock import patch

import pytest

from app.ai import classifier
from app.ai.category_mapping import classify_by_rules
from app.analytics.severity import count_low_ratings, derive_severity, is_complaint, is_severe
from app.models import ClassificationSource, FeedbackCategory, Severity


# ---------------------------------------------------------------------------
# The complaint/severity rule, which everything else in the analytics depends on
# ---------------------------------------------------------------------------


def ratings(overall, punctuality, cleanliness, crowding, driver):
    return {
        "overall_rating": overall,
        "punctuality_rating": punctuality,
        "cleanliness_rating": cleanliness,
        "crowding_rating": crowding,
        "driver_behavior_rating": driver,
    }


@pytest.mark.parametrize(
    "values,expected",
    [
        # Overall rating is 3 or better: not a complaint, whatever else says.
        (ratings(5, 5, 5, 5, 5), Severity.LOW),
        (ratings(3, 3, 3, 3, 3), Severity.LOW),
        (ratings(4, 1, 1, 1, 1), Severity.LOW),
        # Overall is low: severity grades how broad the problem is.
        (ratings(2, 5, 5, 5, 5), Severity.MEDIUM),
        (ratings(2, 2, 5, 5, 5), Severity.MEDIUM),
        (ratings(2, 2, 2, 5, 5), Severity.HIGH),
        (ratings(1, 1, 1, 1, 5), Severity.HIGH),
        (ratings(1, 1, 1, 1, 1), Severity.CRITICAL),
    ],
)
def test_derive_severity(values, expected):
    assert derive_severity(values) == expected


def test_a_single_weak_dimension_is_not_a_complaint():
    """4/5 overall with one bad dimension is feedback, not a complaint.

    This is the case that broke the first version of the rule: counting any
    low rating as a complaint labelled 98% of the seeded data a complaint.
    """
    severity = derive_severity(ratings(4, 4, 4, 1, 4))
    assert severity == Severity.LOW
    assert is_complaint(severity) is False


def test_complaint_and_low_severity_are_the_same_statement():
    """severity == LOW must mean exactly "not a complaint", with no gap."""
    for overall in range(1, 6):
        for others in range(1, 6):
            severity = derive_severity(ratings(overall, others, others, others, others))
            assert is_complaint(severity) == (severity != Severity.LOW)
            assert is_complaint(severity) == (overall <= 2)


def test_severe_is_high_or_critical_only():
    assert is_severe(Severity.CRITICAL) is True
    assert is_severe(Severity.HIGH) is True
    assert is_severe(Severity.MEDIUM) is False
    assert is_severe(Severity.LOW) is False


def test_count_low_ratings():
    assert count_low_ratings(ratings(5, 5, 5, 5, 5)) == 0
    assert count_low_ratings(ratings(1, 2, 3, 4, 5)) == 2
    assert count_low_ratings(ratings(1, 1, 1, 1, 1)) == 5


# ---------------------------------------------------------------------------
# Comment classification: rules, model, thresholds and fallback behaviour
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "comment,expected",
    [
        # Both examples given in the case study itself.
        ("The bus is always packed after 6 PM.", FeedbackCategory.CROWDING),
        ("Driver skipped the university stop.", FeedbackCategory.SERVICE_DRIVER),
        ("Bus was 25 minutes late this morning.", FeedbackCategory.PUNCTUALITY),
        ("The floor was covered in litter.", FeedbackCategory.CLEANLINESS),
    ],
)
def test_keyword_rules_handle_the_obvious_cases(comment, expected):
    assert classify_by_rules(comment) == expected


def test_rules_return_nothing_when_no_keyword_matches():
    assert classify_by_rules("The ticket machine would not take my card.") is None
    assert classify_by_rules("") is None
    assert classify_by_rules(None) is None


def test_driver_beats_stop_on_a_tie():
    """The case study's own example depends on this tie-break."""
    assert classify_by_rules("Driver skipped the university stop.") == FeedbackCategory.SERVICE_DRIVER


def test_classify_comment_always_returns_something():
    for comment in ["", None, "   ", "asdfghjkl qwerty zxcvbn"]:
        result = classifier.classify_comment(comment)
        assert isinstance(result.category, FeedbackCategory)
        assert isinstance(result.source, ClassificationSource)


def test_classifier_falls_back_to_rules_when_the_model_is_missing():
    with patch.object(classifier, "_load_model", return_value=None):
        result = classifier.classify_comment("The bus was completely packed.")
    assert result.category == FeedbackCategory.CROWDING
    assert result.source == ClassificationSource.RULES


def test_classifier_falls_back_when_the_model_raises():
    broken = type("Broken", (), {"predict_proba": lambda self, x: (_ for _ in ()).throw(RuntimeError())})()
    with patch.object(classifier, "_load_model", return_value=broken):
        result = classifier.classify_comment("Waited 40 minutes for a late bus.")
    assert result.source == ClassificationSource.RULES
    assert result.category == FeedbackCategory.PUNCTUALITY


def test_low_confidence_prediction_is_discarded():
    """Below the threshold the model's guess is dropped in favour of the rules."""
    import numpy as np

    class Unsure:
        classes_ = np.array([member.value for member in FeedbackCategory])

        def predict_proba(self, comments):
            # Six near-equal probabilities - roughly 0.167 each.
            return np.array([[1 / 6] * 6])

    with patch.object(classifier, "_load_model", return_value=Unsure()):
        result = classifier.classify_comment("The bus was completely packed.")

    assert result.source == ClassificationSource.RULES
    assert result.category == FeedbackCategory.CROWDING


def test_ai_disabled_skips_the_model_entirely():
    with patch.object(classifier.settings, "AI_ENABLED", False):
        with patch.object(classifier, "_classify_with_model") as model_call:
            result = classifier.classify_comment("Filthy seats and rubbish everywhere.")
            model_call.assert_not_called()
    assert result.category == FeedbackCategory.CLEANLINESS


def test_classify_endpoint(client):
    response = client.post("/ai/classify", json={"comment": "The bus is always packed after 6 PM."})
    assert response.status_code == 200
    body = response.json()
    assert body["category"] == "crowding"
    assert body["label"] == "Crowding"
    assert body["source"] in ("model", "rules")


def test_classify_endpoint_rejects_an_empty_comment(client):
    assert client.post("/ai/classify", json={"comment": ""}).status_code == 422


def test_ai_status_reports_the_active_strategy(client):
    body = client.get("/ai/status").json()
    assert body["active_strategy"] in ("model", "keyword_rules")
    assert isinstance(body["model_available"], bool)


def test_category_labels_endpoint(client):
    body = client.get("/ai/categories").json()
    assert body["service_driver"] == "Service/Driver"
    assert len(body) == 6


# ---------------------------------------------------------------------------
# Submission API
# ---------------------------------------------------------------------------


def base_payload(route_id: int, **overrides) -> dict:
    payload = {
        "route_id": route_id,
        "overall_rating": 2,
        "punctuality_rating": 2,
        "cleanliness_rating": 4,
        "crowding_rating": 1,
        "driver_behavior_rating": 4,
    }
    payload.update(overrides)
    return payload


def test_submit_feedback_derives_category_and_severity(client, seeded_route):
    route_id = seeded_route["route"].id
    response = client.post(
        "/feedback",
        json=base_payload(route_id, comment="The bus was completely packed after 6 PM."),
    )
    assert response.status_code == 201
    body = response.json()

    # Three low ratings (overall, punctuality, crowding) -> high severity.
    assert body["severity"] == "high"
    assert body["category"] == "crowding"
    assert body["classified_by"] in ("model", "rules")
    assert body["data_source"] == "user_submitted"


def test_manual_category_overrides_the_classifier(client, seeded_route):
    route_id = seeded_route["route"].id
    response = client.post(
        "/feedback",
        json=base_payload(
            route_id,
            comment="The bus was completely packed.",
            category="cleanliness",
        ),
    )
    assert response.status_code == 201
    assert response.json()["category"] == "cleanliness"
    assert response.json()["classified_by"] == "manual"


def test_manual_severity_overrides_the_rule(client, seeded_route):
    route_id = seeded_route["route"].id
    response = client.post(
        "/feedback", json=base_payload(route_id, severity="critical")
    )
    assert response.status_code == 201
    assert response.json()["severity"] == "critical"


def test_ai_failure_does_not_block_submission(client, seeded_route):
    """The whole point of the fallback chain: a broken model must not lose feedback."""
    route_id = seeded_route["route"].id
    with patch(
        "app.services.feedback_service.classify_comment",
        side_effect=RuntimeError("model exploded"),
    ):
        response = client.post(
            "/feedback", json=base_payload(route_id, comment="Totally packed bus.")
        )

    assert response.status_code == 201
    assert response.json()["category"] == "other"


def test_ratings_outside_1_to_5_are_rejected(client, seeded_route):
    route_id = seeded_route["route"].id
    assert client.post("/feedback", json=base_payload(route_id, overall_rating=0)).status_code == 422
    assert client.post("/feedback", json=base_payload(route_id, overall_rating=6)).status_code == 422


def test_unknown_route_is_rejected(client):
    assert client.post("/feedback", json=base_payload(9999)).status_code == 400


def test_trip_must_belong_to_the_route(client, seeded_route, db_session):
    from app.models import Route

    other = Route(
        route_number="77", route_name="Other", origin="X", destination="Y", active=True
    )
    db_session.add(other)
    db_session.commit()

    response = client.post(
        "/feedback",
        json=base_payload(other.id, trip_id=seeded_route["trip"].id),
    )
    assert response.status_code == 400
    assert "belongs to route" in response.json()["detail"]


def test_update_recalculates_severity(client, seeded_route):
    route_id = seeded_route["route"].id
    created = client.post("/feedback", json=base_payload(route_id)).json()
    assert created["severity"] == "high"

    updated = client.put(
        f"/feedback/{created['id']}",
        json={
            "overall_rating": 5,
            "punctuality_rating": 5,
            "crowding_rating": 5,
        },
    ).json()
    # No longer a complaint, so severity must fall back to low.
    assert updated["severity"] == "low"


def test_filters_and_search(client, seeded_route):
    route_id = seeded_route["route"].id
    client.post(
        "/feedback",
        json=base_payload(route_id, comment="Driver was rude", category="service_driver"),
    )
    client.post(
        "/feedback",
        json=base_payload(
            route_id,
            comment="All good",
            category="other",
            overall_rating=5,
            punctuality_rating=5,
            cleanliness_rating=5,
            crowding_rating=5,
            driver_behavior_rating=5,
        ),
    )

    by_category = client.get("/feedback", params={"category": "service_driver"}).json()
    assert by_category["total"] == 1

    complaints = client.get("/feedback", params={"complaints_only": True}).json()
    assert complaints["total"] == 1
    assert complaints["items"][0]["category"] == "service_driver"

    search = client.get("/feedback", params={"search": "rude"}).json()
    assert search["total"] == 1

    detail = search["items"][0]
    assert detail["route_number"] == "42"
    assert detail["is_complaint"] is True
    assert detail["time_slot_label"] is not None


def test_delete_feedback(client, seeded_route):
    created = client.post("/feedback", json=base_payload(seeded_route["route"].id)).json()
    assert client.delete(f"/feedback/{created['id']}").status_code == 200
    assert client.get(f"/feedback/{created['id']}").status_code == 404
