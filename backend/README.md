# Backend — FastAPI service

Stores routes, buses, stops, trips and passenger feedback, and computes every
analytics figure from the database on request. Nothing on the dashboard is
pre-computed or hard-coded.

## Layout

```
app/
├── main.py            FastAPI app, CORS, startup (create tables), /health
├── core/              settings (env) and logging
├── db/                engine, session, create_all
├── models/            SQLAlchemy ORM: route, bus, stop, trip, feedback
├── schemas/           Pydantic request/response models (mirrored in frontend/src/types)
├── routers/           routes, trips (+ buses), feedback (+ /ai), analytics
├── services/          route_service, trip_service, feedback_service
├── analytics/         overview · severity · time_analysis · trends · deterioration · rankings
└── ai/                classifier (model + training), category_mapping (keyword rules)
tests/                 pytest suite: test_routes, test_feedback, test_analytics
```

## Run

```bash
pip install -r requirements.txt

# optional: train the comment classifier (falls back to keyword rules if skipped)
python -m app.ai.classifier --train

# seed demo data (from the repo root)
python ../scripts/seed_database.py --reset

uvicorn app.main:app --reload        # http://127.0.0.1:8000, docs at /docs
```

Configuration is read from `../.env` (see `../.env.example`). Every variable
has a working default, so the API runs on SQLite with no `.env` at all.

## Test

```bash
python -m pytest tests -v
```

The tests use a throwaway SQLite file in the system temp directory.

## Key rules

- **Complaint / severity** — `analytics/severity.py`. A rating ≤ 2 is *low*.
  Feedback is a complaint when `overall_rating` is low; severity grades how
  many of the five ratings are low (1–2 medium, 3–4 high, 5 critical).
- **Route Health Score** — `analytics/rankings.py`. Weighted sum of five
  normalised components; `GET /analytics/methodology` publishes the weights.
- **Deterioration** — `analytics/deterioration.py`. Last N days vs the N days
  before; ±10 % on the average rating flips the label.
- **AI is optional** — `ai/classifier.py` falls back to keyword rules and then
  to `Other`; a failing model never blocks a submission.
