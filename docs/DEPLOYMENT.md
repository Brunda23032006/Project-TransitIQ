# Deployment

Three ways to run Transit Insight, from a laptop to a public URL judges can
open on their own. The API needs Python 3.11+ and a database URL; the
dashboard is a static Vite build that needs to know the API origin.

## 1. Local development (no containers)

```bash
# backend
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
cd backend && python -m app.ai.classifier --train && cd ..   # optional
python scripts/seed_database.py --reset
cd backend && uvicorn app.main:app --reload && cd ..          # :8000

# frontend (second terminal)
cd frontend && npm install && npm run dev                     # :5173
```

SQLite is used by default (`transport.db` at the repo root). The Vite dev
server proxies `/api/*` to `http://127.0.0.1:8000`, so no CORS setup is
needed.

## 2. Docker Compose

```bash
docker compose up
```

| Service | Image | URL |
|---|---|---|
| `postgres` | `postgres:16-alpine` | localhost:5432 |
| `backend` | `python:3.12-slim` + bind-mounted repo | http://localhost:8000 |
| `frontend` | `node:22-alpine` + Vite dev server | http://localhost:5173 |

The backend container installs requirements, trains the classifier, seeds
the database on first boot (later boots find data and skip), then serves.
Credentials come from `.env` (`POSTGRES_USER`, `POSTGRES_PASSWORD`,
`POSTGRES_DB`) with `transport/transport/transport` as defaults.

This uses the official base images with bind mounts rather than custom
images, so it is a development/demo setup. It was written against the
images' documented behaviour and has not been executed on the development
machine (Docker was not installed there).

## 3. Public URL: Render (API + PostgreSQL) and Vercel (frontend)

This is the path for online judging. `render.yaml` and `frontend/vercel.json`
are in the repository, so both sides are one-click once the repo is on GitHub.

### Step 1 — backend on Render

1. Render dashboard → **New → Blueprint** → select the repository. The
   blueprint creates the web service `transit-insight-api` and a free
   PostgreSQL database `transit-insight-db`, wires `DATABASE_URL`, and
   generates `ADMIN_TOKEN` and `SECRET_KEY`.
2. The build installs requirements and trains the classifier; the first boot
   seeds the demo data (about a minute), then serves. Health check: `/health`.
3. Note the service URL, e.g. `https://transit-insight-api.onrender.com`, and
   open `/docs` to confirm it is up.
4. Environment tab → copy the generated **`ADMIN_TOKEN`** somewhere safe.

### Step 2 — frontend on Vercel

1. Vercel → **Add New → Project** → import the repo → set **Root Directory**
   to `frontend` (the framework preset is detected from `vercel.json`).
2. Environment variable `VITE_API_BASE_URL` = the Render URL, no trailing
   slash. Vite inlines it at build time, so add it before the first deploy.
3. Deploy. `vercel.json` rewrites every path to `index.html`, so deep links
   like `/routes-analytics/1` work on refresh.

### Step 3 — connect them

1. In Render → Environment, set `CORS_ORIGINS` to the Vercel URL (comma-
   separated if you also want a custom domain), save; Render redeploys.
2. Open the Vercel URL. The sidebar should show **AI classifier active**,
   and the Dashboard should load with 10,395 feedback rows.

### What the two demo safeguards do

| Setting | Effect |
|---|---|
| `DEMO_REFRESH_DATES=true` | On every startup the generated history is shifted forward by whole days so it ends today. Judges opening the demo weeks after deployment still see a full "last 30 days" and a live "this month". Rows submitted through the form keep their real timestamps. |
| `ADMIN_TOKEN=<generated>` | `DELETE` endpoints and `POST /admin/reset-demo` require the `X-Admin-Token` header. Everything else — including creating and editing routes/trips and submitting feedback — stays open so judges can exercise the CRUD pages. The UI asks for the token once when a delete is attempted. |

Restore the dataset at any time (for example after someone has been creative
with the CRUD pages):

```bash
curl -X POST https://<api-host>/admin/reset-demo -H "X-Admin-Token: <token>"
```

### Free-tier realities

- Render free web services sleep after ~15 minutes idle; the first request
  then takes 30–60 s. The frontend shows "may be starting up" on timeout. Hit
  the URL yourself shortly before judging, or add an external uptime pinger.
- Render's free PostgreSQL is time-limited (check the current terms; it has
  been 90 days). If the demo needs to outlive that, point `DATABASE_URL` at a
  free Neon or Supabase Postgres instead — nothing else changes.
- Free CPU is modest: the network-wide analytics endpoints that take
  100–200 ms locally can take 2–3× that. Still well inside the frontend's
  30 s timeout.

### Alternatives

Any static host (Netlify, Cloudflare Pages, GitHub Pages with an SPA
fallback) for the frontend and any Python host with managed Postgres
(Railway, Fly.io, a VM) for the API work the same way. The whole contract is
two variables: `VITE_API_BASE_URL` on the frontend build and `CORS_ORIGINS`
on the API, plus the start command shown in `render.yaml`.

## Operational notes

- **No authentication beyond the admin token.** Reads, creates and edits are
  open by design for the demo. Put the API behind an identity-aware proxy or
  add a login before using it with real data.
- **Analytics recompute per request.** ~10k feedback rows answer in
  36–52 ms per route and 100–200 ms network-wide on a laptop. Beyond ~100k
  rows, cache per (route, day) or materialise daily aggregates (see
  `docs/ANALYTICS.md`).
- **Schema changes** on a live Postgres need a migration tool; this
  repository only ships `create_all` (see `docs/DATABASE.md`).
