# API reference

Base URL: `http://127.0.0.1:8000` locally. Interactive docs at `/docs` (Swagger UI) and `/redoc`; the OpenAPI document at `/openapi.json` is the authority if this page and the code ever disagree.

All responses are JSON. Errors use FastAPI's `{"detail": "..."}` shape; validation errors return 422 with a list of `{loc, msg, type}`.

## Conventions

**Pagination.** Every list endpoint takes `limit` (default 50, max 500) and `offset` (default 0), and returns:

```json
{ "items": [...], "total": 10395, "limit": 50, "offset": 0, "has_more": true }
```

**Dates.** ISO 8601, e.g. `2026-08-01T00:00:00`. Times are naive local times.

**Enums.**

| enum | values |
|---|---|
| category | `crowding` `punctuality` `cleanliness` `service_driver` `route_stop` `other` |
| severity | `low` `medium` `high` `critical` |
| trip status | `scheduled` `completed` `delayed` `cancelled` |
| trend status | `improving` `stable` `deteriorating` `insufficient_data` |
| classified_by | `manual` `model` `rules` |
| data_source | `generated` `user_submitted` (`nyc_311` is defined but no rows use it - see README → Dataset) |

---

## System

### `GET /health`

```json
{ "status": "ok", "database": "connected", "ai_enabled": true }
```

`status` is `degraded` if `SELECT 1` fails.

---

### `POST /admin/reset-demo`

Drops every table and reloads `data/processed/*.csv`. Only available when `ADMIN_TOKEN` is configured (404 otherwise) and requires the `X-Admin-Token` header (401 otherwise). Intended for the hosted demo.

**Admin token.** When `ADMIN_TOKEN` is set, every `DELETE` endpoint below also requires `X-Admin-Token`; reads, creates and updates stay open.

## Routes

### `GET /routes`

Query: `active` (bool), `search` (matches number or name), `limit`, `offset`.

### `GET /routes/{route_id}`

Returns the route with its stops ordered by `sequence`. 404 if missing.

### `POST /routes` → 201

```json
{ "route_number": "42", "route_name": "City Centre - University Campus",
  "origin": "City Centre Interchange", "destination": "University Campus", "active": true }
```

409 if `route_number` already exists.

### `PUT /routes/{route_id}`

Partial update. `route_name`, `origin`, `destination`, `active` are optional; `route_number` cannot be changed.

### `DELETE /routes/{route_id}`

Cascades to the route's stops, trips and feedback. Returns `{"detail": "Route 1 deleted"}`.

### `GET /routes/{route_id}/stops` · `POST /routes/{route_id}/stops` → 201

```json
{ "stop_name": "Guildhall", "sequence": 2 }
```

409 if the route already has a stop at that sequence.

---

## Buses

`GET /buses` (query `active`), `GET /buses/{id}`, `POST /buses` → 201, `PUT /buses/{id}`, `DELETE /buses/{id}`.

```json
{ "registration_number": "BUS-1000", "model": "Volvo B8L", "capacity": 85, "active": true }
```

---

## Trips

### `GET /trips`

Query: `route_id`, `bus_id`, `status`, `start_date`, `end_date` (both on `scheduled_departure`), `limit`, `offset`. Newest first.

Each trip includes two computed fields:

```json
{ "id": 1, "route_id": 1, "bus_id": 3,
  "scheduled_departure": "2026-09-15T17:10:00", "actual_departure": "2026-09-15T17:24:30",
  "scheduled_arrival": "2026-09-15T17:50:00", "actual_arrival": "2026-09-15T18:06:12",
  "status": "delayed", "created_at": "...",
  "departure_delay_minutes": 14.5, "arrival_delay_minutes": 16.2 }
```

### `POST /trips` → 201

`scheduled_arrival` must be after `scheduled_departure` (422 otherwise). `route_id` must exist (400). `bus_id` optional.

### `PUT /trips/{trip_id}` · `DELETE /trips/{trip_id}`

Deleting a trip sets `trip_id = NULL` on linked feedback rather than deleting it.

---

## Feedback

### `GET /feedback`

Powers the Complaint Explorer. Filters combine with AND.

| query | meaning |
|---|---|
| `route_id`, `trip_id` | exact match |
| `category`, `severity` | enum match |
| `time_slot` | slot key, e.g. `16_19`; 400 on an unknown key |
| `complaints_only` | `true` → severity above `low` only |
| `search` | case-insensitive substring on `comment` |
| `start_date`, `end_date` | on `submitted_at` |

Items are `FeedbackDetail`, which adds `route_number`, `route_name`, `is_complaint`, `time_slot`, `time_slot_label` to the stored row.

### `POST /feedback` → 201

```json
{ "route_id": 1, "trip_id": null, "bus_id": null,
  "overall_rating": 2, "punctuality_rating": 2, "cleanliness_rating": 4,
  "crowding_rating": 1, "driver_behavior_rating": 4,
  "comment": "Driver skipped the university stop.",
  "category": null, "severity": null }
```

- `category` omitted → predicted from `comment` (model, then keyword rules, then `other`). Supplying it records `classified_by: manual`.
- `severity` omitted → derived from the five ratings. Supplying it overrides.
- Ratings outside 1–5 → 422. Unknown route/bus → 400. Trip on a different route → 400.

Response:

```json
{ "id": 10396, "route_id": 1, "category": "service_driver", "severity": "high",
  "classified_by": "model", "data_source": "user_submitted", "submitted_at": "...", ... }
```

### `GET /feedback/{id}` · `PUT /feedback/{id}` · `DELETE /feedback/{id}`

`PUT` accepts any subset of ratings, `comment`, `category`, `severity`. If any rating changes and no `severity` is supplied, severity is re-derived.

---

## Analytics

All analytics endpoints accept these optional filters: `route_id`, `start_date`, `end_date`, `category`, `severity`. Filters are applied in SQL before any computation.

### `GET /analytics/overview`

Everything the dashboard needs in one call.

```json
{
  "ratings": { "feedback_count": 10395, "average_overall_rating": 3.06, "average_punctuality_rating": 2.91, "average_cleanliness_rating": 2.97, "average_crowding_rating": 2.87, "average_driver_behavior_rating": 2.94 },
  "complaints": { "total_feedback": 10395, "total_complaints": 3225, "complaints_this_month": 381,
                  "complaints_this_week": 60, "severe_complaints": 2427,
                  "complaint_rate": 0.3102, "severe_rate": 0.2335 },
  "active_routes": 9, "total_routes": 10, "deteriorating_routes": 3,
  "categories": [ { "category": "crowding", "label": "Crowding", "count": 776, "share": 0.2406 }, ... ],
  "severities":  [ { "severity": "low", "label": "Low", "count": 7170, "share": 0.6898 }, ... ],
  "time_slots":  [ { "time_slot": "16_19", "label": "4-7 PM", "feedback_count": 2164,
                     "complaint_count": 1010, "severe_count": 864, "complaint_rate": 0.4667,
                     "average_overall_rating": 2.66 }, ... ],
  "insights": [ { "key": "network_worst_slot", "tone": "negative",
                  "text": "4-7 PM has the highest complaint density across the network (47% of feedback in that window).",
                  "value": 0.4667, "time_slot": "16_19" }, ... ],
  "generated_at": "2026-09-16T15:02:11"
}
```

### `GET /analytics/routes`

One row per route, worst health score first. Routes with fewer than 10 entries carry `confident: false` and are listed after the confidently scored ones; routes with no feedback appear last with `health_score: null` and `trend_status: insufficient_data`. `rating_change_pct` is `null` whenever either comparison window has fewer than 5 entries.

```json
[ { "route_id": 2, "route_number": "18", "route_name": "Riverside - Industrial Park", "active": true,
    "feedback_count": 1350, "average_overall_rating": 2.3, "complaint_count": 807,
    "complaint_rate": 0.5978, "severe_count": 747, "health_score": 29.3, "confident": true,
    "trend_status": "deteriorating", "rating_change_pct": -19.0,
    "top_issue": "Punctuality", "worst_time_slot": "4-7 PM" }, ... ]
```

### `GET /analytics/routes/{route_id}`

Query: `start_date`, `end_date`, `days` (comparison window, default 30). The case study's example output.

```json
{
  "route_id": 1, "route_number": "42", "route_name": "City Centre - University Campus",
  "ratings": { ... }, "complaints": { ... },
  "top_issues": [ { "category": "crowding", "label": "Crowding", "count": 377, "share": 0.3267 },
                  { "category": "punctuality", "label": "Punctuality", "count": 257, "share": 0.2227 } ],
  "worst_time_slot": { "time_slot": "16_19", "label": "4-7 PM", "feedback_count": 418, "complaint_count": 377, "complaint_rate": 0.9019, ... },
  "categories": [...], "severities": [...], "time_slots": [...],
  "health": {
    "health_score": 31.5, "feedback_count": 1980, "confident": true, "reason": null,
    "components": {
      "raw": { "average_overall_rating": 2.3, "average_punctuality_rating": 1.96,
               "complaint_rate": 0.5828, "severe_rate": 0.5348, "rating_change_pct": -24.88 },
      "normalised": { "rating": 0.325, "punctuality": 0.24, "complaint_rate": 0.4172,
                      "severity_rate": 0.4652, "trend": 0.0 },
      "weighted_contribution": { "rating": 0.1137, "punctuality": 0.048, "complaint_rate": 0.0834,
                                 "severity_rate": 0.0698, "trend": 0.0 } },
    "weights": { "rating": 0.35, "punctuality": 0.2, "complaint_rate": 0.2, "severity_rate": 0.15, "trend": 0.1 },
    "trend_status": "deteriorating" },
  "comparison": {
    "period_days": 30, "current_period_start": "...", "current_period_end": "...",
    "previous_period_start": "...", "previous_period_end": "...",
    "current":  { "feedback_count": 336, "complaint_count": 290, "overall_rating": 1.6, ... },
    "previous": { "feedback_count": 307, "complaint_count": 209, "overall_rating": 2.13, ... },
    "changes":  { "overall_rating_change_pct": -24.88, "complaint_count_change_pct": 38.76, ... },
    "rating_change_pct": -24.88, "status": "deteriorating", "has_enough_data": true,
    "min_feedback_per_period": 5 },
  "insights": [ ... ]
}
```

### `GET /analytics/trends`

Query: `period` = `daily` | `weekly` | `monthly` (400 otherwise), plus the standard filters.

```json
{ "period": "weekly", "route_id": 1,
  "points": [ { "period_start": "2026-03-23T00:00:00", "feedback_count": 36, "complaint_count": 17,
                "severe_count": 14, "complaint_rate": 0.4722, "average_overall_rating": 2.67,
                "average_punctuality_rating": 2.22, "rating_moving_average": 2.67 }, ... ] }
```

### `GET /analytics/complaints`

The `complaints` block from `/overview`, with filters.

### `GET /analytics/time-slots` · `GET /analytics/severity` · `GET /analytics/categories`

The corresponding arrays from `/overview`. `/categories` takes `complaints_only` (default `true`).

### `GET /analytics/rankings`

Query: `days` plus the standard filters. Best route first; each row is the `health` object above plus `rank`, `route_id`, `route_number`, `route_name`.

### `GET /analytics/methodology`

The constants the engine uses, so a client can display them without hard-coding.

```json
{ "health_score_weights": { "rating": 0.35, "punctuality": 0.2, "complaint_rate": 0.2,
                            "severity_rate": 0.15, "trend": 0.1 },
  "deterioration_threshold_pct": -10.0, "improvement_threshold_pct": 10.0,
  "min_feedback_per_period": 5, "min_feedback_for_confident_score": 10,
  "trend_saturation_pct": 20.0, "low_rating_threshold": 2,
  "time_slots": [ { "key": "06_08", "label": "6-8 AM", "start_hour": 6, "end_hour": 8 }, ... ],
  "severity_rule": { "0 low ratings": "low (not counted as a complaint)", "1-2 low ratings": "medium",
                     "3-4 low ratings": "high", "5 low ratings": "critical",
                     "definition": "a rating of 2 or below counts as low" } }
```

---

## AI

### `GET /ai/status`

```json
{ "ai_enabled": true, "model_available": true, "model_path": ".../classifier.joblib",
  "min_confidence": 0.35, "active_strategy": "model" }
```

`active_strategy` is `keyword_rules` when AI is disabled or the model file is missing.

### `POST /ai/classify`

Classifies without storing. Used by the feedback form for a live preview.

```json
// request
{ "comment": "The bus is always packed after 6 PM." }
// response
{ "category": "crowding", "label": "Crowding", "source": "model", "confidence": 0.7475 }
```

`confidence` is `null` when `source` is `rules`. Empty comment → 422.

### `GET /ai/categories`

```json
{ "crowding": "Crowding", "punctuality": "Punctuality", "cleanliness": "Cleanliness",
  "service_driver": "Service/Driver", "route_stop": "Route/Stop", "other": "Other" }
```
