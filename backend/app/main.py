import subprocess
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import REPO_ROOT, settings
from app.core.logging import get_logger, setup_logging
from app.db.database import create_all, engine, refresh_demo_dates
from app.routers import (
    analytics,
    assistant,
    diversions,
    feedback,
    incidents,
    journey,
    require_admin,
    routes,
    trips,
)

logger = get_logger(__name__)

DESCRIPTION = """
TransitIQ — Public Transport Intelligence & Dynamic Diversion Platform.

Commuter feedback, real-time journey planning, dynamic route diversion controls,
and operations analytics for Mysore City Bus transportation network.
"""


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    # Creates any missing tables from the ORM metadata on startup.
    create_all()
    logger.info("Database ready at %s", settings.DATABASE_URL.split("@")[-1])
    logger.info("AI_ENABLED=%s", settings.AI_ENABLED)
    if settings.DEMO_REFRESH_DATES:
        try:
            shifted = refresh_demo_dates()
            if shifted:
                logger.info("Demo history shifted forward by %s day(s) to end today", shifted)
        except SQLAlchemyError:
            logger.exception("Could not refresh demo dates - continuing with the stored ones")
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=DESCRIPTION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_tags=[
        {"name": "Routes", "description": "Bus routes and their stops."},
        {"name": "Buses", "description": "The vehicle fleet."},
        {"name": "Trips", "description": "Scheduled and actual runs of a route."},
        {"name": "Feedback", "description": "Passenger submissions and the complaint explorer."},
        {"name": "Analytics", "description": "Aggregations, rankings, trends and insights."},
        {"name": "AI", "description": "Optional comment classification."},
        {"name": "System", "description": "Health checks."},
    ],
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(SQLAlchemyError)
async def handle_database_error(request: Request, exc: SQLAlchemyError):
    # Log the real error, return a generic message - database internals should
    # not reach the client.
    logger.exception("Database error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "A database error occurred. Check the server logs."},
    )


app.include_router(routes.router)
app.include_router(trips.router)
app.include_router(feedback.router)
app.include_router(analytics.router)
app.include_router(feedback.ai_router)
app.include_router(journey.router)
app.include_router(diversions.router)
app.include_router(incidents.router)
app.include_router(assistant.router)


@app.get("/", tags=["System"], summary="API metadata")
def root():
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health", tags=["System"], summary="Liveness and database check")
def health():
    database_ok = True
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        logger.exception("Health check could not reach the database")
        database_ok = False

    return {
        "status": "ok" if database_ok else "degraded",
        "database": "connected" if database_ok else "unreachable",
        "ai_enabled": settings.AI_ENABLED,
    }


@app.post(
    "/admin/reset-demo",
    tags=["System"],
    summary="Re-seed the demo dataset (admin token required)",
    dependencies=[Depends(require_admin)],
)
def reset_demo():
    """Drops every table and reloads data/processed/*.csv. Only available when
    ADMIN_TOKEN is configured, so a public demo can be restored after someone
    has been creative with the CRUD pages."""
    if not settings.ADMIN_TOKEN:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Demo reset is disabled (ADMIN_TOKEN is not set)")
    script = Path(REPO_ROOT) / "scripts" / "seed_database.py"
    result = subprocess.run(
        [sys.executable, str(script), "--reset"],
        capture_output=True,
        text=True,
        timeout=900,
        cwd=REPO_ROOT,
    )
    if result.returncode != 0:
        logger.error("Demo reset failed: %s", result.stderr[-2000:])
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Demo reset failed - check the server logs")
    return {"detail": "Demo data reset", "summary": result.stdout.strip().splitlines()[-8:]}
