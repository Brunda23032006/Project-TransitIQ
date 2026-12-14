"""Loads the processed dataset into the database.

    python scripts/seed_database.py                # generate if needed, then load
    python scripts/seed_database.py --reset        # drop and recreate tables first
    python scripts/seed_database.py --regenerate   # force a fresh generation
    python scripts/seed_database.py --no-shift     # keep the CSV dates as they are

Feedback is inserted through the same severity rule the API uses, so a seeded
row and a row submitted through the form are built identically. Categories come
from the processed CSV rather than the classifier - the seed data is not a test
of the model, and running the classifier over 10,000 rows would make seeding
needlessly slow.

Timestamps are shifted forward by whole days so the 180-day history ends on the
day of seeding. The analytics measure "the last 30 days" and "this month"
against the clock, so without this a dataset generated weeks ago would show a
network that went silent. Shifting by whole days keeps every time-of-day slot
exactly as generated; the shift applied is printed and recorded nowhere else,
because every row is synthetic and says so (data_source = generated).
"""

from __future__ import annotations

import argparse
import csv
import sys
from datetime import datetime, timedelta
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(REPO_ROOT / "backend"))
sys.path.insert(0, str(SCRIPT_DIR))

from sqlalchemy import func, select  # noqa: E402

from app.analytics.severity import derive_severity  # noqa: E402
from app.db.database import SessionLocal, create_all, drop_all  # noqa: E402
from app.models import (  # noqa: E402
    Bus,
    ClassificationSource,
    DataSource,
    Diversion,
    DiversionSkippedStop,
    DiversionStatus,
    DiversionTempStop,
    DiversionType,
    Feedback,
    FeedbackCategory,
    Incident,
    IncidentStatus,
    Route,
    Stop,
    Trip,
    TripStatus,
)

PROCESSED_DIR = REPO_ROOT / "data" / "processed"
BATCH_SIZE = 2000


def read_csv(name: str) -> list[dict]:
    path = PROCESSED_DIR / f"{name}.csv"
    if not path.exists():
        raise FileNotFoundError(path)
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


# Whole-day offset applied to every trip and feedback timestamp. Set in main().
TIME_SHIFT = timedelta(0)


def parse_datetime(value: str) -> datetime | None:
    return datetime.fromisoformat(value) + TIME_SHIFT if value else None


def trip_key_string(value: str) -> str:
    """The shifted scheduled_departure in the form used to link feedback to trips."""
    return parse_datetime(value).isoformat(sep=" ", timespec="seconds")


def compute_time_shift(feedback_rows: list[dict], today: datetime | None = None) -> timedelta:
    """Whole days needed to move the latest feedback timestamp onto today."""
    latest = max(datetime.fromisoformat(row["submitted_at"]) for row in feedback_rows)
    today = today or datetime.now()
    days = (today.date() - latest.date()).days
    return timedelta(days=max(0, days))


def parse_bool(value: str) -> bool:
    return value.strip().lower() == "true"


def ensure_processed_files(regenerate: bool) -> None:
    required = [PROCESSED_DIR / f"{name}.csv" for name in ("routes", "stops", "buses", "trips", "feedback")]
    if regenerate or not all(path.exists() for path in required):
        print("Processed dataset missing or regeneration requested - building it now.")
        import process_dataset

        process_dataset.main()
        print()


def seed_routes(session, rows: list[dict]) -> dict[str, int]:
    session.add_all(
        [
            Route(
                route_number=row["route_number"],
                route_name=row["route_name"],
                origin=row["origin"],
                destination=row["destination"],
                distance_km=float(row.get("distance_km", 10.0)),
                estimated_duration_min=int(row.get("estimated_duration_min", 30)),
                active=parse_bool(row["active"]),
            )
            for row in rows
        ]
    )
    session.commit()
    return {
        number: route_id
        for route_id, number in session.execute(select(Route.id, Route.route_number)).all()
    }


def seed_stops(session, rows: list[dict], route_ids: dict[str, int]) -> None:
    session.add_all(
        [
            Stop(
                route_id=route_ids[row["route_number"]],
                stop_name=row["stop_name"],
                sequence=int(row["sequence"]),
                latitude=float(row["latitude"]) if row.get("latitude") else None,
                longitude=float(row["longitude"]) if row.get("longitude") else None,
                address=row.get("address"),
                is_active=parse_bool(row.get("is_active", "True")),
            )
            for row in rows
        ]
    )
    session.commit()


def seed_buses(session, rows: list[dict]) -> dict[str, int]:
    session.add_all(
        [
            Bus(
                registration_number=row["registration_number"],
                model=row["model"],
                capacity=int(row["capacity"]),
                active=parse_bool(row["active"]),
            )
            for row in rows
        ]
    )
    session.commit()
    return {
        registration: bus_id
        for bus_id, registration in session.execute(
            select(Bus.id, Bus.registration_number)
        ).all()
    }


def seed_trips(
    session, rows: list[dict], route_ids: dict[str, int], bus_ids: dict[str, int]
) -> dict[tuple[str, str], int]:
    """Insert trips and return a lookup keyed by (route_number, scheduled_departure)."""
    for start in range(0, len(rows), BATCH_SIZE):
        session.add_all(
            [
                Trip(
                    route_id=route_ids[row["route_number"]],
                    bus_id=bus_ids.get(row["registration_number"]),
                    scheduled_departure=parse_datetime(row["scheduled_departure"]),
                    scheduled_arrival=parse_datetime(row["scheduled_arrival"]),
                    actual_departure=parse_datetime(row["actual_departure"]),
                    actual_arrival=parse_datetime(row["actual_arrival"]),
                    status=TripStatus(row["status"]),
                )
                for row in rows[start : start + BATCH_SIZE]
            ]
        )
        session.commit()
        print(f"    trips {min(start + BATCH_SIZE, len(rows)):>6,} / {len(rows):,}")

    number_by_id = {
        route_id: number for number, route_id in route_ids.items()
    }
    lookup: dict[tuple[str, str], int] = {}
    for trip_id, route_id, departure in session.execute(
        select(Trip.id, Trip.route_id, Trip.scheduled_departure)
    ).all():
        key = (number_by_id[route_id], departure.isoformat(sep=" ", timespec="seconds"))
        # Several buses can share a departure slot; the first is enough to link.
        lookup.setdefault(key, trip_id)
    return lookup


def seed_feedback(
    session,
    rows: list[dict],
    route_ids: dict[str, int],
    bus_ids: dict[str, int],
    trip_ids: dict[tuple[str, str], int],
) -> None:
    unmatched_trips = 0

    for start in range(0, len(rows), BATCH_SIZE):
        batch = []
        for row in rows[start : start + BATCH_SIZE]:
            ratings = {
                "overall_rating": int(row["overall_rating"]),
                "punctuality_rating": int(row["punctuality_rating"]),
                "cleanliness_rating": int(row["cleanliness_rating"]),
                "crowding_rating": int(row["crowding_rating"]),
                "driver_behavior_rating": int(row["driver_behavior_rating"]),
            }
            trip_key = (row["route_number"], trip_key_string(row["scheduled_departure"]))
            trip_id = trip_ids.get(trip_key)
            if trip_id is None:
                unmatched_trips += 1

            batch.append(
                Feedback(
                    route_id=route_ids[row["route_number"]],
                    trip_id=trip_id,
                    bus_id=bus_ids.get(row["registration_number"]),
                    **ratings,
                    category=FeedbackCategory(row["category"]),
                    # Same rule the API applies, so seeded and live rows agree.
                    severity=derive_severity(ratings),
                    comment=row["comment"] or None,
                    # The seed CSV carries the category, so it was not predicted.
                    classified_by=ClassificationSource.MANUAL,
                    data_source=DataSource.GENERATED,
                    submitted_at=parse_datetime(row["submitted_at"]),
                )
            )
        session.add_all(batch)
        session.commit()
        print(f"    feedback {min(start + BATCH_SIZE, len(rows)):>6,} / {len(rows):,}")

    if unmatched_trips:
        print(f"    note: {unmatched_trips} feedback rows had no matching trip and were left unlinked")


def seed_diversions_and_incidents(session, route_ids: dict[str, int]) -> None:
    now = datetime.now()
    r201_id = route_ids.get("201")
    if r201_id:
        div1 = Diversion(
            route_id=r201_id,
            title="Chamundi Hill Dasara Utsava Traffic Restriction",
            reason="Chamundeshwari Vardhanti and festival chariot procession. Traffic blocked near Palace and Hardinge Circle.",
            diversion_type=DiversionType.FESTIVAL,
            status=DiversionStatus.ACTIVE,
            start_time=now - timedelta(hours=6),
            end_time=now + timedelta(hours=18),
            summary="Buses diverted via MG Road and Lalitha Mahal Road directly to Chamundi Foothills, skipping Palace and Hardinge Circle.",
            extra_distance_km=2.2,
            extra_duration_min=10,
        )
        session.add(div1)
        session.flush()

        p_stop = session.execute(
            select(Stop).where(Stop.route_id == r201_id, Stop.stop_name.ilike("%Palace%"))
        ).scalar_one_or_none()
        h_stop = session.execute(
            select(Stop).where(Stop.route_id == r201_id, Stop.stop_name.ilike("%Hardinge%"))
        ).scalar_one_or_none()
        alt_stop = session.execute(
            select(Stop).where(Stop.route_id == r201_id, Stop.stop_name.ilike("%Zoo%"))
        ).scalar_one_or_none()

        if p_stop:
            session.add(
                DiversionSkippedStop(
                    diversion_id=div1.id,
                    stop_id=p_stop.id,
                    stop_name=p_stop.stop_name,
                    alternative_stop_name="Mysore Zoo (temporary boarding gate)" if alt_stop else "City Bus Stand (CBS)",
                    alternative_stop_id=alt_stop.id if alt_stop else None,
                    notes="Palace gates closed to vehicular traffic due to procession.",
                )
            )
        if h_stop:
            session.add(
                DiversionSkippedStop(
                    diversion_id=div1.id,
                    stop_id=h_stop.id,
                    stop_name=h_stop.stop_name,
                    alternative_stop_name="Mysore Zoo (temporary boarding gate)" if alt_stop else "City Bus Stand (CBS)",
                    alternative_stop_id=alt_stop.id if alt_stop else None,
                    notes="Circle blocked for festival barricades.",
                )
            )

        session.add(
            DiversionTempStop(
                diversion_id=div1.id,
                stop_name="MG Road Junction (Temporary Stand)",
                sequence=3,
                latitude=12.2995,
                longitude=76.6570,
                address="Near Agrahara MG Road Junction",
            )
        )

    r119_id = route_ids.get("119")
    if r119_id:
        div2 = Diversion(
            route_id=r119_id,
            title="KRS Road Pipeline Laying & Resurfacing Diversion",
            reason="Cauvery water pipeline laying work on KRS Road section between Gokulam and Vontikoppal.",
            diversion_type=DiversionType.CONSTRUCTION,
            status=DiversionStatus.SCHEDULED,
            start_time=now + timedelta(days=1),
            end_time=now + timedelta(days=7),
            summary="Northbound trips diverted via Ring Road to Hebbal Industrial Area.",
            extra_distance_km=3.5,
            extra_duration_min=12,
        )
        session.add(div2)

    if r201_id:
        inc1 = Incident(
            route_id=r201_id,
            stop_name="Mysore Palace",
            title="Repeated skipped-stop reports during Dasara festival diversion",
            category="diversion_issue",
            severity="high",
            status=IncidentStatus.INVESTIGATING,
            report_count=7,
            first_reported_at=now - timedelta(hours=5),
            last_reported_at=now - timedelta(minutes=20),
            resolution_notes="Dispatched inspector to Mysore Zoo temporary stop; informed passengers of active diversion notice.",
            is_conflict=True,
            conflict_details="Passengers referenced obsolete schedule board at Varaha Gate stating bus 201 stops every 15 min at Palace.",
        )
        session.add(inc1)

    session.commit()


def print_summary(session) -> None:
    print("\nSeeded database contents:")
    for label, model in (
        ("routes", Route),
        ("stops", Stop),
        ("buses", Bus),
        ("trips", Trip),
        ("feedback", Feedback),
        ("diversions", Diversion),
        ("incidents", Incident),
    ):
        count = session.execute(select(func.count()).select_from(model)).scalar_one()
        print(f"  {label:<11} {count:>7,}")

    first, last = session.execute(
        select(func.min(Feedback.submitted_at), func.max(Feedback.submitted_at))
    ).one()
    print(f"\n  feedback spans {first} to {last}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed the database from the processed dataset")
    parser.add_argument("--reset", action="store_true", help="drop all tables before seeding")
    parser.add_argument("--regenerate", action="store_true", help="rebuild the processed CSVs first")
    parser.add_argument(
        "--no-shift", action="store_true", help="load the CSV timestamps as-is instead of ending today"
    )
    args = parser.parse_args()

    ensure_processed_files(args.regenerate)

    global TIME_SHIFT
    feedback_rows = read_csv("feedback")
    if not args.no_shift:
        TIME_SHIFT = compute_time_shift(feedback_rows)
        if TIME_SHIFT:
            print(f"Shifting all timestamps forward by {TIME_SHIFT.days} day(s) so the history ends today.")

    if args.reset:
        print("Dropping existing tables...")
        drop_all()
    create_all()

    session = SessionLocal()
    try:
        existing = session.execute(select(func.count()).select_from(Route)).scalar_one()
        if existing and not args.reset:
            print(
                f"Database already contains {existing} routes. "
                "Re-run with --reset to rebuild it from scratch."
            )
            return 1

        print("Loading routes and stops...")
        route_ids = seed_routes(session, read_csv("routes"))
        seed_stops(session, read_csv("stops"), route_ids)

        print("Loading buses...")
        bus_ids = seed_buses(session, read_csv("buses"))

        print("Loading trips...")
        trip_ids = seed_trips(session, read_csv("trips"), route_ids, bus_ids)

        print("Loading feedback...")
        seed_feedback(session, feedback_rows, route_ids, bus_ids, trip_ids)

        print("Seeding active diversions and incident groups...")
        seed_diversions_and_incidents(session, route_ids)

        print_summary(session)
        print("\nDone. Start the API with: uvicorn app.main:app --reload --app-dir backend")
        return 0
    finally:
        session.close()


if __name__ == "__main__":
    sys.exit(main())
