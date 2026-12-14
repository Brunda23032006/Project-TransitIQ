"""Route, stop, bus, trip and health endpoints, plus the hosted-demo guards."""

from datetime import datetime, timedelta
from unittest.mock import patch

from app.core.config import settings
from app.db.database import refresh_demo_dates
from app.models import DataSource, Feedback, Trip
from tests.conftest import make_feedback


def test_create_and_read_route(client):
    response = client.post(
        "/routes",
        json={
            "route_number": "99",
            "route_name": "Test Route",
            "origin": "A",
            "destination": "B",
            "active": True,
        },
    )
    assert response.status_code == 201
    created = response.json()
    assert created["route_number"] == "99"

    fetched = client.get(f"/routes/{created['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["route_name"] == "Test Route"
    assert fetched.json()["stops"] == []


def test_duplicate_route_number_is_rejected(client):
    payload = {
        "route_number": "50",
        "route_name": "First",
        "origin": "A",
        "destination": "B",
    }
    assert client.post("/routes", json=payload).status_code == 201
    duplicate = client.post("/routes", json={**payload, "route_name": "Second"})
    assert duplicate.status_code == 409


def test_missing_route_returns_404(client):
    assert client.get("/routes/99999").status_code == 404


def test_route_list_is_paginated(client):
    for number in range(12):
        client.post(
            "/routes",
            json={
                "route_number": f"P{number}",
                "route_name": f"Route {number}",
                "origin": "A",
                "destination": "B",
            },
        )

    page = client.get("/routes", params={"limit": 5, "offset": 0}).json()
    assert page["total"] == 12
    assert len(page["items"]) == 5
    assert page["has_more"] is True

    last = client.get("/routes", params={"limit": 5, "offset": 10}).json()
    assert len(last["items"]) == 2
    assert last["has_more"] is False


def test_update_and_delete_route(client, seeded_route):
    route_id = seeded_route["route"].id

    updated = client.put(f"/routes/{route_id}", json={"active": False})
    assert updated.status_code == 200
    assert updated.json()["active"] is False
    # Fields not supplied must be left alone.
    assert updated.json()["route_name"] == "City Centre - University"

    assert client.delete(f"/routes/{route_id}").status_code == 200
    assert client.get(f"/routes/{route_id}").status_code == 404


def test_stops_keep_their_sequence(client, seeded_route):
    route_id = seeded_route["route"].id
    client.post(f"/routes/{route_id}/stops", json={"stop_name": "Third", "sequence": 3})
    client.post(f"/routes/{route_id}/stops", json={"stop_name": "Second", "sequence": 2})

    stops = client.get(f"/routes/{route_id}/stops").json()
    assert [stop["sequence"] for stop in stops] == [1, 2, 3]

    clash = client.post(f"/routes/{route_id}/stops", json={"stop_name": "Clash", "sequence": 2})
    assert clash.status_code == 409


def test_trip_delay_is_computed_not_stored(client, seeded_route):
    trip_id = seeded_route["trip"].id
    trip = client.get(f"/trips/{trip_id}").json()
    # Fixture departs 9 minutes late.
    assert trip["departure_delay_minutes"] == 9.0
    assert trip["status"] == "delayed"


def test_trip_rejects_arrival_before_departure(client, seeded_route):
    departure = datetime.now()
    response = client.post(
        "/trips",
        json={
            "route_id": seeded_route["route"].id,
            "scheduled_departure": departure.isoformat(),
            "scheduled_arrival": (departure - timedelta(minutes=10)).isoformat(),
        },
    )
    assert response.status_code == 422


def test_trip_rejects_unknown_route(client):
    departure = datetime.now()
    response = client.post(
        "/trips",
        json={
            "route_id": 4242,
            "scheduled_departure": departure.isoformat(),
            "scheduled_arrival": (departure + timedelta(minutes=30)).isoformat(),
        },
    )
    assert response.status_code == 400


def test_bus_crud_and_duplicate_registration(client):
    payload = {"registration_number": "BUS-9001", "model": "Optare Solo", "capacity": 40}
    created = client.post("/buses", json=payload)
    assert created.status_code == 201
    bus_id = created.json()["id"]

    assert client.post("/buses", json=payload).status_code == 409

    updated = client.put(f"/buses/{bus_id}", json={"active": False})
    assert updated.json()["active"] is False

    listed = client.get("/buses", params={"active": False}).json()
    assert listed["total"] == 1

    assert client.delete(f"/buses/{bus_id}").status_code == 200
    assert client.get(f"/buses/{bus_id}").status_code == 404


def test_health_endpoint(client):
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"


def test_delete_is_open_when_no_admin_token_is_configured(client, seeded_route):
    assert settings.ADMIN_TOKEN == ""
    assert client.delete(f"/routes/{seeded_route['route'].id}").status_code == 200


def test_delete_requires_the_admin_token_when_configured(client, seeded_route):
    route_id = seeded_route["route"].id
    with patch.object(settings, "ADMIN_TOKEN", "judge-secret"):
        assert client.delete(f"/routes/{route_id}").status_code == 401
        assert client.delete(f"/routes/{route_id}", headers={"X-Admin-Token": "wrong"}).status_code == 401
        # Creating and editing stay open without the token.
        assert client.put(f"/routes/{route_id}", json={"active": False}).status_code == 200
        assert client.delete(f"/routes/{route_id}", headers={"X-Admin-Token": "judge-secret"}).status_code == 200
    assert client.get(f"/routes/{route_id}").status_code == 404


def test_reset_demo_is_disabled_without_a_token(client):
    assert client.post("/admin/reset-demo").status_code == 404


def test_refresh_demo_dates_moves_only_generated_history(db_session, seeded_route):
    """The hosted demo must always end today; real submissions keep their dates."""
    route = seeded_route["route"]
    trip = seeded_route["trip"]
    old = datetime(2026, 1, 10, 17, 30, 5)
    generated = make_feedback(route.id, (2, 2, 4, 1, 4), old, trip_id=trip.id)
    submitted = make_feedback(route.id, (5, 5, 5, 5, 5), old)
    submitted.data_source = DataSource.USER_SUBMITTED
    trip.scheduled_departure = old.replace(minute=0)
    trip.scheduled_arrival = old.replace(minute=40)
    trip.actual_departure = old.replace(minute=9)
    trip.actual_arrival = None
    db_session.add_all([generated, submitted])
    db_session.commit()

    today = datetime(2026, 3, 1).date()
    shifted = refresh_demo_dates(today=today)
    assert shifted == 50

    db_session.expire_all()
    moved = db_session.get(Feedback, generated.id)
    kept = db_session.get(Feedback, submitted.id)
    assert moved.submitted_at == datetime(2026, 3, 1, 17, 30, 5)   # date moved, time of day intact
    assert kept.submitted_at == old                                 # user-submitted row untouched
    moved_trip = db_session.get(Trip, trip.id)
    assert moved_trip.scheduled_departure == datetime(2026, 3, 1, 17, 0, 5)
    assert moved_trip.actual_departure == datetime(2026, 3, 1, 17, 9, 5)
    assert moved_trip.actual_arrival is None
    # Nothing to do on a second run the same day.
    assert refresh_demo_dates(today=today) == 0
