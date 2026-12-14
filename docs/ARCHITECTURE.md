# Architecture

## Overview

```
                    ┌─────────────────────────┐
                    │       Passenger         │
                    │ Feedback Web Interface  │
                    └────────────┬────────────┘
                                 │
                                 ▼
                    ┌─────────────────────────┐
                    │       React Frontend    │
                    │ Dashboard / Feedback UI │
                    └────────────┬────────────┘
                                 │ REST API
                                 ▼
                    ┌─────────────────────────┐
                    │       FastAPI Backend   │
                    │ Routes / Trips /        │
                    │ Feedback / Analytics    │
                    └──────┬──────────┬───────┘
                           │          │
                           ▼          ▼
                ┌──────────────┐   ┌───────────────┐
                │ PostgreSQL   │   │ AI Classifier │
                │ Database     │   │ Comment →     │
                │ (SQLite dev) │   │ Category      │
                └──────┬───────┘   └───────────────┘
                       │
                       ▼
              ┌──────────────────────┐
              │ Python Analytics     │
              │                      │
              │ • Route Ranking      │  analytics/rankings.py
              │ • Complaint Analysis │  analytics/overview.py
              │ • Time Analysis      │  analytics/time_analysis.py
              │ • Severity Analysis  │  analytics/severity.py
              │ • Trend Detection    │  analytics/trends.py
              │ • Deterioration      │  analytics/deterioration.py
              └──────────┬───────────┘
                         │
                         ▼
              ┌──────────────────────┐
              │ Admin Dashboard      │
              │ Charts / Insights /  │
              │ Route Performance    │
              └──────────────────────┘
```

Browser to API: JSON over HTTP. In development the Vite dev server proxies
`/api` to port 8000; in production the frontend is built with
`VITE_API_BASE_URL` and the backend allows that origin via `CORS_ORIGINS`.

## Request lifecycle: `GET /analytics/routes/1`

1. `routers/analytics.py::route_detail` checks the route exists (404 otherwise).
2. `analytics/overview.load_feedback(db, route_id=1)` runs one `SELECT ... JOIN routes` with the filters applied **in SQL**, and returns a pandas DataFrame with derived columns (`is_complaint`, `is_severe`, `time_slot`, ...).
3. The router calls, in turn: `overview.rating_summary`, `overview.complaint_summary`, `overview.top_issues`, `time_analysis.worst_time_slot`, `overview.category_breakdown`, `severity.severity_breakdown`, `time_analysis.time_slot_breakdown`, `rankings.route_health_score`, `deterioration.compare_periods`, `overview.route_insights`. Each takes the same frame.
4. The results are assembled into a `RouteSummary` Pydantic model and serialised.

There is no analytics table in the database and no cache. Every number is recomputed. Measured locally with curl against the 10,395-row SQLite database (single uvicorn worker, Windows laptop, 6 runs each): the single-route summary `GET /analytics/routes/{id}` takes 35–58 ms; the network-wide endpoints `/analytics/overview`, `/analytics/rankings` and `/analytics/routes`, which run the period comparison for every route, take 110–220 ms.

## Request lifecycle: `POST /feedback`

1. `routers/feedback.py::submit_feedback` receives a `FeedbackCreate` (ratings validated 1–5 by Pydantic).
2. `services/feedback_service.create_feedback`:
   - `validate_references` — route must exist; if `trip_id` is given the trip must belong to that route; bus must exist.
   - `resolve_category` — if the payload has a category, it is `manual`. Otherwise `ai/classifier.classify_comment` runs: model → rules → `Other`. Any exception inside is caught and falls through.
   - `analytics/severity.derive_severity` — from the five ratings unless a severity was supplied.
   - `build_feedback` → `Feedback` row with `data_source = user_submitted`, commit.
3. `FeedbackRead` is returned with `classified_by` telling the client how the category was decided.

The seed script (`scripts/seed_database.py`) uses the same `derive_severity`, so seeded rows and submitted rows obey identical rules.

## Backend layout

```
backend/
├── app/
│   ├── main.py                 FastAPI app, CORS, startup (create_all), /health
│   ├── core/
│   │   ├── config.py           pydantic-settings; reads .env; normalises postgres:// URLs
│   │   └── logging.py
│   ├── db/
│   │   ├── database.py         engine (SQLite FK pragma), SessionLocal, get_db, create_all
│   │   └── base.py             DeclarativeBase
│   ├── models/                 route, bus, stop, trip (+TripStatus), feedback (+category/severity enums)
│   ├── schemas/                Page envelope (__init__), route, trip (+bus), feedback (+AI), analytics
│   ├── routers/
│   │   ├── routes.py           /routes, /routes/{id}/stops
│   │   ├── trips.py            /trips and /buses
│   │   ├── feedback.py         /feedback and /ai (status, classify, categories)
│   │   └── analytics.py        /analytics/*
│   ├── services/
│   │   ├── route_service.py    route + stop persistence
│   │   ├── trip_service.py     trip + bus persistence
│   │   └── feedback_service.py create + classify + severity
│   ├── analytics/
│   │   ├── overview.py         SQL → DataFrame; rating/complaint summaries; categories; insights
│   │   ├── severity.py         THE complaint/severity rule; severity distribution
│   │   ├── time_analysis.py    time slots, per-slot metrics, worst period
│   │   ├── trends.py           daily/weekly/monthly series + moving average
│   │   ├── deterioration.py    equal-window comparison, trend label
│   │   └── rankings.py         Route Health Score, rank_routes
│   └── ai/
│       ├── classifier.py       classify_comment (3-tier fallback) + training (--train)
│       └── category_mapping.py keyword → category rules, tie-break order
├── tests/                      test_routes, test_feedback, test_analytics
├── README.md
└── requirements.txt
```

## Frontend layout

```
frontend/src/
├── main.tsx                 React root + BrowserRouter
├── App.tsx                  routes → pages
├── index.css                Tailwind + design tokens (validated chart palette)
├── types/index.ts           TypeScript mirrors of the Pydantic schemas
├── services/api.ts          Axios client, describeError(), useApi() loader hook
├── components/
│   ├── Sidebar.tsx          navigation + AI status indicator
│   ├── Layout.tsx           app shell: sidebar, mobile drawer, outlet
│   ├── StatCard.tsx         headline number tile
│   ├── RouteCard.tsx        the case study's per-route summary card
│   ├── Filters.tsx          route / category / severity / date filters
│   ├── ui.tsx               Card, badges, AsyncSection, table helpers
│   ├── format.ts            number/date formatting, colour maps
│   └── chartTheme.tsx       shared Recharts axis/tooltip config
├── charts/
│   ├── RatingTrend.tsx
│   ├── ComplaintTrend.tsx   complaint volume + time-of-day density
│   ├── CategoryChart.tsx    donut + table
│   ├── SeverityChart.tsx
│   └── RoutePerformance.tsx health-score bars + rating-dimension bars
└── pages/
    ├── Dashboard.tsx        network view with filters
    ├── RouteAnalytics.tsx   per-route detail, ranking table, methodology
    ├── Complaints.tsx       complaint explorer
    ├── Feedback.tsx         passenger submission form
    ├── Routes.tsx           route CRUD
    └── Trips.tsx            trip CRUD + fleet
```

`AsyncSection` wraps every data-driven block and renders loading skeletons, an error card with retry, or an empty state, so the pages never show a blank hole.

## Design decisions

**SQLite by default, Postgres in Docker/production.** SQLAlchemy makes the models identical; the only backend-specific code is hour extraction in the complaint explorer's time-slot filter (`strftime` vs `extract`) and `PRAGMA foreign_keys=ON` for SQLite.

**Analytics in pandas, not SQL.** The aggregations (groupby, resample, rolling mean) are a few lines each in pandas and are easy to unit-test on an in-memory frame. Filters that reduce the row count (route, date range, category, severity) are pushed into SQL so the frame is never bigger than it needs to be.

**One analytics module per concern.** The six modules mirror the six boxes in the diagram. They share only the numeric helpers in `analytics/__init__.py`, and the dependency direction is fixed: `severity`, `time_analysis`, `trends` and `deterioration` depend on nothing else in the package; `rankings` uses `deterioration`; `overview` uses the rest to build insights.

**Enums stored as VARCHAR + CHECK, not native enums.** Identical behaviour on SQLite and Postgres, and adding a category is a code change rather than an `ALTER TYPE`.

**No derived-metrics table.** The case study warns against duplicating calculated data. Recomputing keeps a single source of truth. Trip delay is a Python property for the same reason.

**AI is a leaf, not a dependency.** Only `services/feedback_service.py` and `routers/feedback.py` import from `app.ai`. scikit-learn is imported lazily inside `ai/classifier.py`, so removing it leaves everything except `source: model` predictions working.

**Frontend types are hand-mirrored, not generated.** The API is small enough that `types/index.ts` is readable in one screen. `/docs` remains the authority.

**Single-axis charts.** Rating (1–5) and complaint volume are two charts side by side, never two y-axes on one chart.

## Scaling notes

The current design recomputes analytics per request from a full-table scan filtered by indexes. Realistic ceilings and the next step at each:

| Rows | Behaviour | Next step |
|---|---|---|
| 10k (demo) | 35–58 ms per route summary, 110–220 ms for network-wide endpoints (measured) | nothing |
| 100k | not measured; expected to scale roughly linearly with rows loaded | cache `route_summary` per (route, day) with invalidation on POST /feedback |
| 1M+ | not measured | nightly job writes daily aggregates per (route, slot, category); analytics read those |

The `feedback` indexes on `(route_id, submitted_at)` and `(category, severity)` already match the filters the loader applies.
