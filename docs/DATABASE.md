# Database

Five tables, one schema for SQLite (development default) and PostgreSQL
(Docker / production). SQLAlchemy 2.0 ORM models live in
`backend/app/models/`; tables are created on startup by
`app.db.database.create_all()`.

## Schema

```
routes            buses               stops
──────            ─────               ─────
id PK             id PK               id PK
route_number UQ   registration_no UQ  route_id FK → routes (CASCADE)
route_name        model               stop_name
origin            capacity            sequence
destination       active              UNIQUE(route_id, sequence)
active            created_at
created_at

trips                                 feedback
─────                                 ────────
id PK                                 id PK
route_id FK → routes (CASCADE)        route_id FK → routes (CASCADE)
bus_id   FK → buses  (SET NULL)       trip_id  FK → trips  (SET NULL)
scheduled_departure                   bus_id   FK → buses  (SET NULL)
actual_departure  (nullable)          overall_rating          1-5  CHECK
scheduled_arrival                     punctuality_rating      1-5  CHECK
actual_arrival    (nullable)          cleanliness_rating      1-5  CHECK
status  scheduled|completed|          crowding_rating         1-5  CHECK
        delayed|cancelled             driver_behavior_rating  1-5  CHECK
created_at                            category    (6 values)
                                      severity    low|medium|high|critical
INDEX (route_id, scheduled_departure) comment     (nullable text)
                                      classified_by  manual|model|rules
                                      data_source    generated|nyc_311|user_submitted
                                      submitted_at
                                      INDEX (route_id, submitted_at)
                                      INDEX (category, severity)
```

## Relationships

| From | To | On delete | Why |
|---|---|---|---|
| `stops.route_id` | `routes` | CASCADE | A stop has no meaning without its route |
| `trips.route_id` | `routes` | CASCADE | Same |
| `trips.bus_id` | `buses` | SET NULL | Retiring a bus must not erase its history |
| `feedback.route_id` | `routes` | CASCADE | Deleting a route deletes its feedback (the UI warns) |
| `feedback.trip_id` | `trips` | SET NULL | Feedback outlives a deleted trip, just unlinked |
| `feedback.bus_id` | `buses` | SET NULL | Same |

Foreign keys are enforced on SQLite too, via `PRAGMA foreign_keys=ON` on
every connection (`app/db/database.py`).

## Enumerations

Stored as `VARCHAR` with a `CHECK` constraint rather than native enum types,
so SQLite and PostgreSQL behave identically and adding a value is a code
change, not an `ALTER TYPE`. Definitions: `models/feedback.py`
(`FeedbackCategory`, `Severity`, `ClassificationSource`, `DataSource`) and
`models/trip.py` (`TripStatus`).

| Column | Values |
|---|---|
| `feedback.category` | `crowding`, `punctuality`, `cleanliness`, `service_driver`, `route_stop`, `other` |
| `feedback.severity` | `low` (not a complaint), `medium`, `high`, `critical` |
| `feedback.classified_by` | `manual` (supplied by the client), `model` (AI), `rules` (keywords) |
| `feedback.data_source` | `generated` (seed), `nyc_311`, `user_submitted` (form / API) |
| `trips.status` | `scheduled`, `completed`, `delayed`, `cancelled` |

## Derived, not stored

- **Trip delay** is a Python property (`actual_departure - scheduled_departure`)
  computed when a trip is read.
- **Every analytics figure** — averages, complaint counts, time-slot metrics,
  health scores, trends — is computed per request from the `feedback` table.
  There is no aggregates table and no cache (see `docs/ANALYTICS.md`).
- **Severity** *is* stored, but it is always written by the same rule
  (`analytics/severity.py`) whether the row comes from the API or the seed
  script, and it is recomputed when ratings change via `PUT /feedback/{id}`.

The case study's suggested `passenger_rating` and `overall_rating` describe
the same thing, so only `overall_rating` exists.

## Indexes

The two composite indexes on `feedback` match the filters the analytics
loader pushes into SQL: `(route_id, submitted_at)` for per-route date ranges
and `(category, severity)` for the distribution and complaint-explorer
filters. `trips (route_id, scheduled_departure)` serves the trip list and the
feedback-to-trip link in the seed script.

## Configuration

| Variable | Default | Notes |
|---|---|---|
| `DATABASE_URL` | `sqlite:///<repo>/transport.db` | Any SQLAlchemy URL. `postgres://` and `postgresql://` are normalised to `postgresql+psycopg://` automatically. |

Schema changes: edit the model, then rebuild the database
(`python scripts/seed_database.py --reset`). There is no migration tool in
this repository; for a long-lived production database add one (Alembic) before
the first schema change after go-live.
