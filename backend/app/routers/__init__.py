"""Shared router dependencies."""

import secrets

from fastapi import Header, HTTPException, status

from app.core.config import settings


def require_admin(x_admin_token: str | None = Header(default=None)) -> None:
    """Guard for destructive endpoints on a public deployment.

    When ADMIN_TOKEN is unset (local development, tests) everything stays open.
    When it is set, deletes and the demo reset need the token in X-Admin-Token,
    so a visitor to the hosted demo cannot wipe the routes everyone else is
    looking at. Creating and editing stay open so the CRUD screens remain
    usable without a token.
    """
    if not settings.ADMIN_TOKEN:
        return
    if not x_admin_token or not secrets.compare_digest(x_admin_token, settings.ADMIN_TOKEN):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "This action needs the admin token (X-Admin-Token header).",
        )
