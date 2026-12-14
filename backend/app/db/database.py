"""Engine, session factory and table creation.

SQLite is the default so the project runs with no database server installed;
set DATABASE_URL to a postgresql+psycopg://... URL for Docker and production.
"""

from collections.abc import Generator
from datetime import date

from sqlalchemy import create_engine, event, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.db.base import Base


def _build_engine() -> Engine:
    if settings.is_sqlite:
        # check_same_thread=False is required because FastAPI serves requests
        # from a threadpool while SQLite connections are thread-bound by default.
        return create_engine(
            settings.DATABASE_URL,
            connect_args={"check_same_thread": False},
            future=True,
        )
    return create_engine(settings.DATABASE_URL, pool_pre_ping=True, future=True)


engine = _build_engine()
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, future=True)


@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, connection_record) -> None:
    """SQLite ignores foreign keys unless they are switched on per connection."""
    if settings.is_sqlite:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency: one session per request, always closed."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_all() -> None:
    """Create any missing tables from the ORM metadata."""
    # Importing the models package registers every table on Base.metadata.
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)


def drop_all() -> None:
    from app import models  # noqa: F401

    Base.metadata.drop_all(bind=engine)


def refresh_demo_dates(today: date | None = None) -> int:
    """Shift the generated demo history forward so its newest row lands on today.

    A hosted demo is judged whenever someone opens it. The analytics measure
    "the last 30 days" against the clock, so a dataset seeded weeks earlier
    would look like a network that went quiet. Shifting by whole days keeps
    every time-of-day slot exactly as generated. Only rows marked
    data_source = generated move (plus the trips of that history); feedback
    submitted through the form keeps its real timestamp. Returns the number
    of days shifted (0 when nothing needed to move).
    """
    from app.models import DataSource, Feedback

    today = today or date.today()
    with SessionLocal() as db:
        latest = db.execute(
            select(Feedback.submitted_at)
            .where(Feedback.data_source == DataSource.GENERATED)
            .order_by(Feedback.submitted_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        if latest is None:
            return 0
        days = (today - latest.date()).days
        if days <= 0:
            return 0

        cutoff = latest
        if settings.is_sqlite:
            modifier = f"+{days} days"
            db.execute(
                text(
                    "UPDATE feedback SET submitted_at = datetime(submitted_at, :m) "
                    "WHERE data_source = 'generated'"
                ),
                {"m": modifier},
            )
            db.execute(
                text(
                    "UPDATE trips SET "
                    "scheduled_departure = datetime(scheduled_departure, :m), "
                    "scheduled_arrival = datetime(scheduled_arrival, :m), "
                    "actual_departure = CASE WHEN actual_departure IS NULL THEN NULL "
                    "ELSE datetime(actual_departure, :m) END, "
                    "actual_arrival = CASE WHEN actual_arrival IS NULL THEN NULL "
                    "ELSE datetime(actual_arrival, :m) END "
                    "WHERE scheduled_departure <= :cutoff"
                ),
                {"m": modifier, "cutoff": cutoff},
            )
        else:
            interval = f"{days} days"
            db.execute(
                text(
                    "UPDATE feedback SET submitted_at = submitted_at + CAST(:iv AS interval) "
                    "WHERE data_source = 'generated'"
                ),
                {"iv": interval},
            )
            db.execute(
                text(
                    "UPDATE trips SET "
                    "scheduled_departure = scheduled_departure + CAST(:iv AS interval), "
                    "scheduled_arrival = scheduled_arrival + CAST(:iv AS interval), "
                    "actual_departure = actual_departure + CAST(:iv AS interval), "
                    "actual_arrival = actual_arrival + CAST(:iv AS interval) "
                    "WHERE scheduled_departure <= :cutoff"
                ),
                {"iv": interval, "cutoff": cutoff},
            )
        db.commit()
    return days
