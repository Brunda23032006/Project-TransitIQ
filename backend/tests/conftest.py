"""Test fixtures.

The database URL is set before any app module is imported, because
app.core.config builds its Settings at import time. Each test session gets its
own SQLite file, which is deleted afterwards.
"""

import os
import tempfile
from datetime import datetime, timedelta

import pytest

TEST_DB_FILE = os.path.join(tempfile.gettempdir(), "transport_test.db")
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_FILE}"
os.environ["AI_ENABLED"] = "true"

from fastapi.testclient import TestClient  # noqa: E402

from app.analytics.severity import derive_severity  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.database import SessionLocal, engine, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import (  # noqa: E402
    Bus,
    ClassificationSource,
    DataSource,
    Feedback,
    FeedbackCategory,
    Route,
    Stop,
    Trip,
    TripStatus,
)


@pytest.fixture(scope="function")
def db_session():
    """A clean database for every test."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def client(db_session):
    """TestClient sharing the test session, so writes are visible to both."""

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def make_feedback(route_id: int, ratings: tuple[int, int, int, int, int], when: datetime,
                  category: FeedbackCategory = FeedbackCategory.OTHER,
                  trip_id: int | None = None) -> Feedback:
    """Build one feedback row. ratings order: overall, punct, clean, crowd, driver."""
    values = {
        "overall_rating": ratings[0],
        "punctuality_rating": ratings[1],
        "cleanliness_rating": ratings[2],
        "crowding_rating": ratings[3],
        "driver_behavior_rating": ratings[4],
    }
    return Feedback(
        route_id=route_id,
        trip_id=trip_id,
        **values,
        category=category,
        severity=derive_severity(values),
        comment=None,
        classified_by=ClassificationSource.MANUAL,
        data_source=DataSource.GENERATED,
        submitted_at=when,
    )


@pytest.fixture
def seeded_route(db_session):
    """One route with a bus, a stop and a trip. No feedback yet."""
    route = Route(
        route_number="42",
        route_name="City Centre - University",
        origin="City Centre",
        destination="University",
        active=True,
    )
    bus = Bus(registration_number="BUS-0001", model="Volvo B8L", capacity=80, active=True)
    db_session.add_all([route, bus])
    db_session.commit()

    db_session.add(Stop(route_id=route.id, stop_name="City Centre", sequence=1))
    departure = datetime.now().replace(hour=17, minute=0, second=0, microsecond=0)
    trip = Trip(
        route_id=route.id,
        bus_id=bus.id,
        scheduled_departure=departure,
        scheduled_arrival=departure + timedelta(minutes=40),
        actual_departure=departure + timedelta(minutes=9),
        actual_arrival=departure + timedelta(minutes=52),
        status=TripStatus.DELAYED,
    )
    db_session.add(trip)
    db_session.commit()
    db_session.refresh(route)
    db_session.refresh(trip)
    return {"route": route, "bus": bus, "trip": trip}


@pytest.fixture
def deteriorating_route(db_session, seeded_route):
    """A route whose ratings drop sharply in the last 30 days.

    Previous window averages 4/5, current window averages 2/5, which is a 50%
    decline - comfortably past the -10% deterioration threshold.
    """
    route = seeded_route["route"]
    now = datetime.now()

    for day in range(35, 60):
        db_session.add(
            make_feedback(route.id, (4, 4, 4, 4, 4), now - timedelta(days=day))
        )
    for day in range(1, 26):
        db_session.add(
            make_feedback(
                route.id, (2, 2, 2, 4, 4), now - timedelta(days=day),
                category=FeedbackCategory.CROWDING,
            )
        )
    db_session.commit()
    return route
