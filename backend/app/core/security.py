import base64
import hashlib
import hmac
import json
import logging
import secrets
import time
from datetime import UTC, datetime
from functools import lru_cache
from typing import Any

from fastapi import HTTPException, Request, Response, status

from app.core.config import settings

logger = logging.getLogger(__name__)


class AuthConfigurationError(RuntimeError):
    """Raised when CRM_PASSWORD is not configured on the server."""


class InvalidSessionError(ValueError):
    """Raised when a session token is missing, malformed, tampered with, or expired."""


@lru_cache
def _process_fallback_secret() -> bytes:
    """Generate a CSPRNG signing key once per process when SESSION_SECRET_KEY is unset."""
    logger.warning(
        "SESSION_SECRET_KEY is not set; using an in-memory signing key. "
        "Active sessions will expire on server restart."
    )
    return secrets.token_bytes(32)


def _get_signing_key() -> bytes:
    """Return the HMAC-SHA256 signing key bytes."""
    if settings.SESSION_SECRET_KEY:
        return settings.SESSION_SECRET_KEY.encode("utf-8")
    return _process_fallback_secret()


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode(encoded + padding)


def verify_crm_password(candidate: str) -> bool:
    """Verify the supplied crm_password in constant time without a database table."""
    configured = settings.CRM_PASSWORD
    if not configured:
        logger.error("CRM_PASSWORD is not configured; denying login request.")
        raise AuthConfigurationError(
            "CRM_PASSWORD is not configured. Set it in backend/.env before signing in."
        )
    # Hash both inputs first so compare_digest also hides password length differences.
    expected_digest = hashlib.sha256(configured.encode("utf-8")).digest()
    candidate_digest = hashlib.sha256(candidate.encode("utf-8")).digest()
    return hmac.compare_digest(expected_digest, candidate_digest)


def create_session_token() -> tuple[str, datetime]:
    """Create a stateless HMAC-SHA256 signed session token expiring after 30 minutes."""
    now_ts = int(time.time())
    ttl_seconds = max(1, settings.SESSION_EXPIRE_MINUTES) * 60
    exp_ts = now_ts + ttl_seconds
    payload = {
        "sub": "admin",
        "iat": now_ts,
        "exp": exp_ts,
        "jti": secrets.token_hex(8),
    }
    payload_b64 = _b64url_encode(
        json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    )
    signature = hmac.new(
        _get_signing_key(),
        payload_b64.encode("ascii"),
        hashlib.sha256,
    ).digest()
    token = f"{payload_b64}.{_b64url_encode(signature)}"
    return token, datetime.fromtimestamp(exp_ts, tz=UTC)


def verify_session_token(token: str) -> dict[str, Any]:
    """Validate signature, subject, and expiration of a signed session token."""
    if not token or "." not in token:
        raise InvalidSessionError("Malformed session token.")

    parts = token.split(".")
    if len(parts) != 2:
        raise InvalidSessionError("Malformed session token.")

    payload_b64, signature_b64 = parts
    expected_sig = hmac.new(
        _get_signing_key(),
        payload_b64.encode("ascii"),
        hashlib.sha256,
    ).digest()
    if not hmac.compare_digest(_b64url_encode(expected_sig), signature_b64):
        raise InvalidSessionError("Invalid session signature.")

    try:
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise InvalidSessionError("Unreadable session payload.") from exc

    if not isinstance(payload, dict) or payload.get("sub") != "admin":
        raise InvalidSessionError("Invalid session subject.")

    exp_ts = payload.get("exp")
    if not isinstance(exp_ts, int) or int(time.time()) >= exp_ts:
        raise InvalidSessionError("Session has expired. Please sign in again.")

    return payload


def set_session_cookie(response: Response, token: str) -> None:
    """Attach the HttpOnly session cookie with a strict 30-minute max_age."""
    max_age = max(1, settings.SESSION_EXPIRE_MINUTES) * 60
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=token,
        max_age=max_age,
        httponly=True,
        samesite="lax",
        secure=settings.SESSION_COOKIE_SECURE,
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    """Expire and remove the session cookie immediately."""
    response.delete_cookie(
        key=settings.SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        samesite="lax",
        secure=settings.SESSION_COOKIE_SECURE,
    )


def _extract_token(request: Request) -> str | None:
    """Read session token from HttpOnly cookie or optional Bearer Authorization header."""
    cookie_token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if cookie_token:
        return cookie_token
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header[7:].strip() or None
    return None


async def require_admin_session(request: Request) -> dict[str, Any]:
    """FastAPI dependency protecting all CRM endpoints with a 30-minute admin session."""
    token = _extract_token(request)
    if not token:
        logger.warning("Unauthorized access attempt to %s %s (no session token)", request.method, request.url.path)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in.",
        )
    try:
        return verify_session_token(token)
    except InvalidSessionError as exc:
        logger.warning(
            "Rejected invalid/expired session for %s %s: %s",
            request.method,
            request.url.path,
            exc,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc
