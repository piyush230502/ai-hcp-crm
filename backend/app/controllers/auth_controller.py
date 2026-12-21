import logging
import time
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException, Response, status

from app.core.config import settings
from app.core.security import (
    AuthConfigurationError,
    clear_session_cookie,
    create_session_token,
    set_session_cookie,
    verify_crm_password,
)
from app.schemas.auth import (
    AdminLoginRequest,
    AdminLogoutResponse,
    AdminSessionResponse,
)

logger = logging.getLogger(__name__)


async def login(payload: AdminLoginRequest, response: Response) -> AdminSessionResponse:
    """Authenticate using crm_password and issue an HttpOnly 30-minute session cookie."""
    try:
        is_valid = verify_crm_password(payload.crm_password)
    except AuthConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    if not is_valid:
        logger.warning("Failed admin login attempt (invalid crm_password).")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid password. Please try again.",
        )

    token, expires_at = create_session_token()
    set_session_cookie(response, token)
    ttl_seconds = max(1, settings.SESSION_EXPIRE_MINUTES) * 60
    logger.info("Admin session created (expires_at=%s)", expires_at.isoformat())
    return AdminSessionResponse(
        authenticated=True,
        expires_at=expires_at,
        expires_in_seconds=ttl_seconds,
    )


async def get_session(session_payload: dict[str, Any]) -> AdminSessionResponse:
    """Return remaining lifetime details for a verified admin session."""
    exp_ts = int(session_payload["exp"])
    remaining = max(0, exp_ts - int(time.time()))
    return AdminSessionResponse(
        authenticated=True,
        expires_at=datetime.fromtimestamp(exp_ts, tz=UTC),
        expires_in_seconds=remaining,
    )


async def logout(response: Response) -> AdminLogoutResponse:
    """Clear the admin session cookie immediately."""
    clear_session_cookie(response)
    logger.info("Admin session cleared (logout).")
    return AdminLogoutResponse()
