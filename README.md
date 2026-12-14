# Transit Insight — Public Transport Feedback & Service Analytics

Commuter feedback and operations analytics for a city bus operator. Passengers rate journeys across five dimensions and leave a comment; administrators see which routes, time windows and issue categories are getting worse, and why.

**Stack:** Python 3.12 · FastAPI · SQLAlchemy 2 · Pandas · scikit-learn · SQLite (dev) / PostgreSQL (prod) · React 19 · TypeScript · Vite · Tailwind CSS 4 · Recharts 3 · Docker

**Live demo:** <https://transit-insight.vercel.app> · API docs: <https://transit-insight-api.onrender.com/docs> — free tier, so the first load after idle takes 30–60 s.

---

## Contents

- [Project overview](#project-overview)
- [Problem statement](#problem-statement)
- [Solution](#solution)
- [Architecture](#architecture)
- [Technology stack](#technology-stack)
- [Database schema](#database-schema)
- [API documentation](#api-documentation)
- [Analytics methodology](#analytics-methodology)
- [Route ranking formula](#route-ranking-formula)
- [Deterioration formula](#deterioration-formula)
- [AI classification approach](#ai-classification-approach)
- [Dataset](#dataset)
- [Installation](#installation)
- [Environment variables](#environment-variables)
- [Running locally](#running-locally)
- [Docker setup](#docker-setup)
- [Testing](#testing)
- [Deployment](#deployment)
- [Example API requests](#example-api-requests)
- [Example insights](#example-insights)
- [Limitations](#limitations)
- [Future improvements](#future-improvements)

---

## Project overview

Transit Insight is a two-part application:

- A **FastAPI backend** that stores routes, buses, trips and passenger feedback in a relational database, and computes analytics from that data on every request. Nothing on the dashboard is pre-computed or hard-coded.
- A **React dashboard** with six pages: Dashboard (with filters), Route Analytics (per-route detail plus the network ranking), Complaint Explorer, Passenger Feedback form, and CRUD screens for Routes and Trips.

An optional **comment classifier** (TF-IDF + logistic regression) assigns one of six categories to free-text comments. It can be switched off with one environment variable and the application keeps working.

## Problem statement

From the case study: a city bus operator receives passenger feedback through different channels but has difficulty identifying recurring problems with particular routes, buses or time slots. The operator needs to see, per route, the overall rating, the top issues, the worst time of day, the complaint count, and whether things are getting better or worse.

## Solution

The case study gives this example of the output it wants:

```
Route 42
Overall Rating: 2.7/5
Top Issue: Overcrowding
Second Issue: Delays
Worst period: 5 PM–7 PM
Complaints this month: 128
```

`GET /analytics/routes/{route_id}` produces exactly this shape from the database. On the seeded demo data, Route 42 returns:

```
Route 42 — City Centre - University Campus
Overall Rating: 2.30/5
Top Issue: Crowding (33% of complaints)
Second Issue: Punctuality (22%)
Worst period: 4-7 PM (90% complaint rate)
Complaints this month: 172
Trend: Deteriorating (-25.6% vs previous 30 days: 2.13 → 1.59)
Health score: 31.5 / 100
```

Every value above is computed by `backend/app/analytics/` from rows in the `feedback` table. The seed script ends the 180-day history on the day you seed, so the rolling-window figures reproduce on any date; "complaints this month" is month-to-date and depends on the calendar day (172 on 18 September 2026).

## Architecture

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
                │              │   │ Category      │
                └──────┬───────┘   └───────────────┘
                       │
                       ▼
              ┌──────────────────────┐
              │ Python Analytics     │
              │                      │
              │ • Route Ranking      │
              │ • Complaint Analysis │
              │ • Time Analysis      │
              │ • Severity Analysis  │
              │ • Trend Detection    │
              │ • Deterioration      │
              └──────────┬───────────┘
                         │
                         ▼
              ┌──────────────────────┐
              │ Admin Dashboard      │
              │ Charts / Insights /  │
              │ Route Performance    │
              └──────────────────────┘
```

Details in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Technology stack

| Layer | Choice | Why |
|---|---|---|
| API | FastAPI 0.115 | Pydantic validation, automatic OpenAPI docs at `/docs` and `/redoc` |
| ORM | SQLAlchemy 2.0 | Same models on SQLite and PostgreSQL; parameterised queries throughout |
| Analytics | pandas 2.2, numpy | groupby, resample and rolling means; no custom statistics |
| AI | scikit-learn 1.6 | TF-IDF + LogisticRegression; trains in under a second, no GPU |
| Frontend | React 19, TypeScript 5, Vite 6 | Typed API client mirrors the Pydantic schemas |
| Styling | Tailwind CSS 4 | Design tokens in `frontend/src/index.css` |
| Charts | Recharts 3 | Single-axis charts only; palette validated for colour-vision deficiency |
| Infra | Docker Compose | `postgres` + `backend` + `frontend` from official base images |

## Database schema

Five tables. Foreign keys are enforced (including on SQLite, via `PRAGMA foreign_keys=ON`).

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

Two fields exist specifically so the data stays honest:

- `classified_by` records whether the category was typed by a person, predicted by the model, or matched by keyword rules.
- `data_source` marks every generated demo row as `generated`. Rows submitted through the form are `user_submitted`.

Trip delay is **not stored** — it is a property computed from `actual_departure - scheduled_departure` when a trip is read.

The case study's suggested `passenger_rating` and `overall_rating` describe the same thing, so only `overall_rating` exists.

## API documentation

Swagger UI at `/docs`, ReDoc at `/redoc`. Full reference with request/response examples in [docs/API.md](docs/API.md); schema in [docs/DATABASE.md](docs/DATABASE.md).

| Group | Endpoints |
|---|---|
| Routes | `GET/POST /routes`, `GET/PUT/DELETE /routes/{id}`, `GET/POST /routes/{id}/stops` |
| Buses | `GET/POST /buses`, `GET/PUT/DELETE /buses/{id}` |
| Trips | `GET/POST /trips`, `GET/PUT/DELETE /trips/{id}` |
| Feedback | `GET/POST /feedback`, `GET/PUT/DELETE /feedback/{id}` |
| Analytics | `/overview`, `/routes`, `/routes/{id}`, `/trends`, `/complaints`, `/time-slots`, `/severity`, `/categories`, `/rankings`, `/methodology` |
| AI | `GET /ai/status`, `POST /ai/classify`, `GET /ai/categories` |
| System | `GET /health`, `POST /admin/reset-demo` (admin token) |

All list endpoints are paginated (`limit`, `offset`) and return `{items, total, limit, offset, has_more}`. Analytics endpoints accept `route_id`, `start_date`, `end_date`, `category`, `severity` filters.

## Analytics methodology

Full detail in [docs/ANALYTICS.md](docs/ANALYTICS.md). The short version:

**What is a complaint?** A rating of 2 or below is a *low rating*. Feedback is a **complaint** when its `overall_rating` is low. **Severity** grades a complaint by how many of the five ratings are low:

| Condition | Severity |
|---|---|
| `overall_rating` ≥ 3 | `low` (not a complaint) |
| complaint, 1–2 low ratings | `medium` |
| complaint, 3–4 low ratings | `high` |
| complaint, all 5 low | `critical` |

`high` and `critical` are *severe*. One rule (`backend/app/analytics/severity.py`) drives both flags, so they can never disagree.

**Time slots:** 6–8 AM, 8–10 AM, 10 AM–1 PM, 1–4 PM, 4–7 PM, 7–10 PM, 10 PM–6 AM. The *worst* slot is the one with the highest **complaint rate** (not count), among slots with at least 5 feedback entries. Rate, not count, so a busy slot is not flagged just for being busy.

**Top issues:** the two most frequent complaint categories on the route, excluding `Other`.

**Trends:** pandas `resample` to daily / weekly / monthly buckets, with a rolling mean (7 / 4 / 3 buckets) drawn alongside.

## Route ranking formula

```
Health Score = 100 × ( 0.35 × rating
                     + 0.20 × punctuality
                     + 0.20 × complaint
                     + 0.15 × severity
                     + 0.10 × trend )
```

Each component is normalised to 0–1 where 1 is good:

| Component | Normalisation | Weight |
|---|---|---|
| rating | `(avg_overall_rating − 1) / 4` | 0.35 |
| punctuality | `(avg_punctuality_rating − 1) / 4` | 0.20 |
| complaint | `1 − complaint_rate` | 0.20 |
| severity | `1 − severe_rate` | 0.15 |
| trend | `0.5 + rating_change_pct / 40`, clamped to 0–1 | 0.10 |

The trend component saturates at ±20% change, and sits at a neutral 0.5 when there is not enough history to compare. Routes with fewer than 10 feedback entries still get a score but are flagged `confident: false`.

Every `/analytics/rankings` row returns the raw values, normalised components and weighted contributions, so the number can be checked by hand. The Route Analytics page shows this table.

Weights live in `backend/app/analytics/rankings.py`, thresholds in `deterioration.py`. `GET /analytics/methodology` returns them.

## Deterioration formula

Compare two windows of equal length: the last N calendar days including today (default 30, aligned to midnight so the result does not drift through the day) against the N days before that.

```
rating_change_pct = (current_avg − previous_avg) / previous_avg × 100
```

| `rating_change_pct` | Status |
|---|---|
| ≤ −10% | `deteriorating` |
| ≥ +10% | `improving` |
| otherwise | `stable` |
| fewer than 5 entries in either window | `insufficient_data` |

The same percentage change is reported for punctuality, cleanliness, crowding, driver behaviour, complaint count, severe count and feedback volume, so the UI shows the full comparison, not just the verdict.

## AI classification approach

Six categories: Crowding, Punctuality, Cleanliness, Service/Driver, Route/Stop, Other.

**Pipeline:** `TfidfVectorizer(analyzer="char_wb", ngram_range=(3,5))` → `LogisticRegression(class_weight="balanced")`. Character n-grams were chosen over word n-grams because they scored higher on cross-validation (0.650 vs 0.522 on the first 180-row corpus) — they match shared stems like *crowd / crowded / overcrowded*.

**Training data:** 360 hand-written comments, 60 per category, in `data/processed/training_comments.csv`.

**Measured accuracy** (`python -m app.ai.classifier --train`, stratified 75/25 split, seed 42):

```
Hold-out accuracy: 0.722   (90 held-out rows)
5-fold CV accuracy: 0.733 (+/- 0.062)
```

This measures how separable the six categories are *on our corpus*. It is not a claim about accuracy on real passenger comments, which use vocabulary the corpus has never seen. `Other` is the weakest class (recall 0.53) because it is a catch-all.

**Fallback chain** (`backend/app/ai/classifier.py`):

1. Trained model, if `AI_ENABLED=true`, the model file exists, and the top probability ≥ `AI_MIN_CONFIDENCE` (0.35)
2. Keyword rules (`backend/app/ai/category_mapping.py`) — count keyword hits per category, highest wins, ties broken by a documented order
3. `Other`

Every step catches its own exceptions. A test (`test_ai_failure_does_not_block_submission`) confirms feedback is still stored when the classifier raises.

**Severity is not decided by the AI.** It is derived from the ratings by the rule above. Both category and severity can be overridden manually on submission or by `PUT /feedback/{id}`.

The seeded demo comments come from a pool in `scripts/process_dataset.py` that is deliberately **separate** from the training corpus. If they were the same sentences, the classifier would look far more accurate on the demo than it is.

## Dataset

The case study links to <https://catalog.data.gov/dataset/311-service-requests-from-2010-to-present> and describes it as MTA customer feedback. It is the **NYC 311 Service Requests** dataset. We sampled it through the public Socrata API (`python scripts/download_dataset.py`) and checked its 42 fields against what this application needs:

| Needed | In NYC 311? |
|---|---|
| route / trip / bus identifiers | No |
| overall, punctuality, cleanliness, crowding, driver ratings | No |
| free-text passenger comment | No (`descriptor` is a controlled vocabulary; `resolution_description` is agency boilerplate) |
| complaint category | Yes, but a different taxonomy |
| complaint timestamp | Yes |

Nine of eleven required fields are absent. The submission guidelines state the suggested dataset is not mandatory, so the demo data is **generated**:

- `scripts/process_dataset.py` — deterministic generator (seed `20260916`) that writes `data/processed/*.csv` plus `manifest.json` recording provenance. Ten routes with distinct profiles: three deteriorating, two improving, four stable, one deliberately low-volume so the "not enough data" paths are exercised. Evening peaks are modelled as worse than morning peaks.
- `scripts/seed_database.py` — loads the CSVs, deriving severity with the same rule the API uses, and shifts the timestamps by whole days so the history ends on the seeding date (`--no-shift` keeps the CSV dates).

Every generated feedback row carries `data_source = generated`. The generator was parameterised so Route 42 resembles the case study's illustration; the analytics that read it are not aware of this.

| Table | Rows |
|---|---|
| routes | 10 |
| stops | 46 |
| buses | 22 |
| trips | 24,400 |
| feedback | 10,395 (180 days, ending on the seeding date) |

## Installation

Prerequisites: Python 3.11+ (3.12 tested), Node 20+ (24 tested). No database server needed for local use.

```bash
git clone <your-repo-url> TransitInsight
cd TransitInsight

# Backend
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r backend/requirements.txt

# Frontend
cd frontend && npm install && cd ..
```

> **Windows note:** `scipy` is pinned to 1.14.1 because the 1.18.x wheel was blocked by Windows Application Control on our machine. It has no effect on functionality.

## Environment variables

Copy `.env.example` to `.env`. Everything has a working default; the app runs with no `.env` file.

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./transport.db` | SQLAlchemy URL. Use `postgresql+psycopg://...` for Postgres. `postgres://` URLs from hosting providers are normalised automatically. |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated allowed origins |
| `SECRET_KEY` | `change-me-in-production` | Reserved for future auth; not used today |
| `AI_ENABLED` | `true` | `false` = keyword rules only |
| `AI_MIN_CONFIDENCE` | `0.35` | Below this the model's guess is discarded |
| `LOG_LEVEL` | `INFO` | |
| `ADMIN_TOKEN` | *(empty = open)* | Hosted demo: when set, `DELETE` endpoints and `POST /admin/reset-demo` require the `X-Admin-Token` header; the UI asks once |
| `DEMO_REFRESH_DATES` | `false` | Hosted demo: shift the generated history forward at startup so it always ends today |
| `VITE_API_BASE_URL` | *(unset → `/api` via Vite proxy)* | Frontend: where to send API calls in production |

## Running locally

```bash
# 1. Train the classifier (about one second)
cd backend && python -m app.ai.classifier --train && cd ..

# 2. Generate and load the demo data
python scripts/seed_database.py --reset

# 3. Start the API  (http://127.0.0.1:8000, docs at /docs)
cd backend && uvicorn app.main:app --reload && cd ..

# 4. In a second terminal, start the dashboard  (http://127.0.0.1:5173)
cd frontend && npm run dev
```

The Vite dev server proxies `/api/*` to the backend, so no CORS configuration is needed in development.

## Docker setup

```bash
docker compose up --build
```

| Service | URL |
|---|---|
| frontend (Vite) | http://localhost:5173 |
| backend | http://localhost:8000 (docs at /docs) |
| postgres | localhost:5432 |

The compose file uses the official `python` and `node` base images with the repository bind-mounted, so no Dockerfiles are needed. The backend container installs requirements, trains the classifier and seeds the database on first boot (later boots find data and skip).

> Docker was not installed on the development machine, so this configuration was written against the documented behaviour of each image but **has not been executed**. Report any issue and it will be fixed.

## Testing

```bash
cd backend && python -m pytest tests -v
```

79 tests, ~6 seconds, using a throwaway SQLite file. Coverage:

| File | What it checks |
|---|---|
| `test_routes.py` | Route/bus/trip CRUD, 404s, 409 on duplicates, pagination, computed delay, health check |
| `test_feedback.py` | The complaint/severity rule (including `low` ⇔ "not a complaint" for every rating combination); the classifier — both case-study examples, tie-break, fallback on missing/broken model, confidence threshold, `AI_ENABLED=false`; the submission API — auto-classification, manual overrides, AI failure not blocking submission, filters, search |
| `test_analytics.py` | Empty-dataset safety, 24-hour slot coverage, rate-vs-count for worst slot, sample floors, deterioration detection, thresholds, unrounded percentage change, no headline change on thin data, score reconstruction, ranking order, low-sample routes sorted after confident ones, insights quoting the right numbers |

## Deployment

Judged online, so the deployed URL is the demo. `render.yaml` (API + managed PostgreSQL) and `frontend/vercel.json` (SPA rewrite) make it one-click: Render **New → Blueprint**, Vercel **Add New → Project** with root `frontend` and `VITE_API_BASE_URL` set, then paste the Vercel URL into `CORS_ORIGINS`. Two settings keep a public demo healthy: `DEMO_REFRESH_DATES=true` re-anchors the generated history to today on every start, and `ADMIN_TOKEN` protects deletes and `POST /admin/reset-demo` (restore the dataset in one call). Step-by-step instructions and free-tier caveats are in [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Example API requests

```bash
# The case study's example output for a route
curl http://127.0.0.1:8000/analytics/routes/1

# Complaints on route 1 in a date range
curl "http://127.0.0.1:8000/analytics/complaints?route_id=1&start_date=2026-08-01&end_date=2026-08-31"

# Monthly trend for route 1
curl "http://127.0.0.1:8000/analytics/trends?route_id=1&period=monthly"

# Ranking with the score breakdown
curl http://127.0.0.1:8000/analytics/rankings

# Classify a comment without storing it
curl -X POST http://127.0.0.1:8000/ai/classify \
  -H "Content-Type: application/json" \
  -d '{"comment": "The bus is always packed after 6 PM."}'
# → {"category":"crowding","label":"Crowding","source":"model","confidence":0.748}

# Submit feedback (category predicted, severity derived)
curl -X POST http://127.0.0.1:8000/feedback \
  -H "Content-Type: application/json" \
  -d '{"route_id":1,"overall_rating":2,"punctuality_rating":2,"cleanliness_rating":4,
       "crowding_rating":1,"driver_behavior_rating":4,
       "comment":"Driver skipped the university stop."}'
# → category "service_driver", severity "high" (3 of 5 ratings are low)

# Filtered complaint explorer: high-severity crowding complaints in the evening peak
curl "http://127.0.0.1:8000/feedback?category=crowding&severity=high&time_slot=16_19&limit=10"
```

## Example insights

Generated by `backend/app/analytics/overview.py` from the seeded data (seeded 18 September 2026). Each sentence is emitted only when the sample behind it is at least 10 entries.

Network:

- *4-7 PM has the highest complaint density across the network (47% of feedback in that window).*
- *Route 18 has the highest severe complaint rate at 55% of its feedback.*
- *3 route(s) show a rating decline of 10% or more versus the previous 30 days.*

Route 42:

- *Route 42 average rating fell 25.6% compared with the previous 30 days.*
- *Crowding accounts for 33% of complaints on Route 42.*
- *4-7 PM is the worst period on Route 42, with 90% of feedback in that window being a complaint.*

Route table (worst health first):

| Route | Rating | Complaint rate | Health | Trend | Top issue | Worst period |
|---|---|---|---|---|---|---|
| 18 | 2.30 | 60% | 29.3 | Deteriorating −19.0% | Punctuality | 4-7 PM |
| 42 | 2.30 | 58% | 31.5 | Deteriorating −25.6% | Crowding | 4-7 PM |
| 34 | 2.84 | 38% | 49.7 | Deteriorating −16.2% | Crowding | 4-7 PM |
| 55 | 2.95 | 30% | 56.7 | Stable −4.3% | Cleanliness | 4-7 PM |
| 12 | 3.17 | 22% | 63.4 | Stable −0.9% | Service/Driver | 4-7 PM |
| 8 | 3.33 | 20% | 66.4 | Not enough data | Punctuality | 4-7 PM |
| 23 | 3.49 | 13% | 74.4 | Improving +14.6% | Crowding | 4-7 PM |
| 7 | 3.88 | 6% | 78.1 | Stable −0.4% | Crowding | 4-7 PM |
| 91 | 3.76 | 7% | 78.4 | Stable +3.0% | Crowding | 4-7 PM |
| 60 | 4.07 | 3% | 81.9 | Stable −2.2% | Service/Driver | 1-4 PM |

Route 8 is inactive and deliberately thin (45 entries), so its trend is reported as *not enough data* rather than guessed. Routes with fewer than 10 entries are also flagged `confident: false` and listed after the confidently scored ones in the attention table.

## Limitations

- **Demo data is synthetic.** The public dataset the case study names has no ratings, routes or trips. All feedback in the demo is generated and labelled as such.
- **The classifier is trained on 360 sentences we wrote.** 72% hold-out accuracy on that corpus says nothing reliable about real passenger text. On the demo it is only used for form submissions; seeded rows carry their category from the generator.
- **Analytics recompute on every request.** Measured locally with curl against the 10,395-row SQLite database (single uvicorn worker, Windows laptop, 6 runs each): the single-route summary `GET /analytics/routes/{id}` takes 35–58 ms; the network-wide endpoints `/analytics/overview`, `/analytics/rankings` and `/analytics/routes`, which run the period comparison for every route, take 110–220 ms. At millions of rows this would need caching or pre-aggregation (see below).
- **No authentication.** The admin pages are open. The case study did not require auth and adding it would not improve the analytics.
- **Health score weights are a judgement call.** They are documented and exposed, not derived from data.
- **Docker configuration is untested** on the development machine (Docker was not installed).

## Future improvements

- Cache analytics per (route, date range) with invalidation on new feedback, or materialise daily aggregates for large datasets.
- Retrain the classifier on real labelled feedback once the operator has some; add a "was this category right?" control to collect labels.
- Per-bus analytics (the schema already links feedback to buses).
- Simple admin login for the CRUD pages.
- Alerting when a route's status changes to `deteriorating`.
- Import adapter for a real feedback channel (e.g. the operator's CRM export).

---

*Documentation for the analytics in [docs/ANALYTICS.md](docs/ANALYTICS.md), the architecture in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), the API in [docs/API.md](docs/API.md), the schema in [docs/DATABASE.md](docs/DATABASE.md), and deployment in [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).*
