from typing import Any

from fastapi import APIRouter, Depends, Response, status

from app.controllers import auth_controller
from app.core.security import require_admin_session
from app.schemas.auth import (
    AdminLoginRequest,
    AdminLogoutResponse,
    AdminSessionResponse,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/login",
    response_model=AdminSessionResponse,
    status_code=status.HTTP_200_OK,
    summary="Verify crm_password and create a 30-minute admin session",
)
async def login(
    payload: AdminLoginRequest,
    response: Response,
) -> AdminSessionResponse:
    """Authenticate an admin using crm_password (stateless, no DB table)."""
    return await auth_controller.login(payload, response)


@router.get(
    "/session",
    response_model=AdminSessionResponse,
    status_code=status.HTTP_200_OK,
    summary="Check whether the current admin session is still valid",
)
async def get_session(
    session_payload: dict[str, Any] = Depends(require_admin_session),
) -> AdminSessionResponse:
    """Return active session expiration metadata."""
    return await auth_controller.get_session(session_payload)


@router.post(
    "/logout",
    response_model=AdminLogoutResponse,
    status_code=status.HTTP_200_OK,
    summary="Clear the active admin session cookie",
)
async def logout(response: Response) -> AdminLogoutResponse:
    """Sign out and remove the session cookie immediately."""
    return await auth_controller.logout(response)
