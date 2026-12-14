import os
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolve the repository root so the default SQLite file and the AI model
# directory land in predictable places no matter where uvicorn is started from.
# This file is backend/app/core/config.py, so walk up three levels for backend/.
APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # backend/app
BACKEND_DIR = os.path.dirname(APP_DIR)                                  # backend
REPO_ROOT = os.path.dirname(BACKEND_DIR)                                # repo root


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=os.path.join(REPO_ROOT, ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "TransitIQ — Public Transport Intelligence Platform"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    # SQLite by default so the project runs with no database server installed.
    # Set DATABASE_URL to a postgresql+psycopg://... URL in Docker and in production.
    DATABASE_URL: str = f"sqlite:///{os.path.join(REPO_ROOT, 'transport.db')}"

    # Comma-separated list of origins allowed to call the API.
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    SECRET_KEY: str = "change-me-in-production"

    AI_ENABLED: bool = True
    AI_MODEL_PATH: str = os.path.join(APP_DIR, "ai", "model", "classifier.joblib")
    # Below this probability the model's answer is discarded and the comment is
    # left for the keyword rules / "Other" instead of guessing.
    AI_MIN_CONFIDENCE: float = 0.35

    # Hosted demo protection. Empty = open (local development). When set,
    # DELETE endpoints and POST /admin/reset-demo require X-Admin-Token.
    ADMIN_TOKEN: str = ""
    # Hosted demo freshness. When true, generated demo rows are shifted forward
    # by whole days at startup so the 180-day history always ends today.
    DEMO_REFRESH_DATES: bool = False

    LOG_LEVEL: str = "INFO"
    DEFAULT_PAGE_SIZE: int = 50
    MAX_PAGE_SIZE: int = 500

    def model_post_init(self, __context) -> None:
        # Managed Postgres providers (Render, Heroku, Railway) hand out
        # postgres:// URLs. SQLAlchemy needs the dialect+driver form.
        for prefix in ("postgres://", "postgresql://"):
            if self.DATABASE_URL.startswith(prefix):
                self.DATABASE_URL = "postgresql+psycopg://" + self.DATABASE_URL[len(prefix):]
                break

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
