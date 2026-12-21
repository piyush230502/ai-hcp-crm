from datetime import datetime

from pydantic import BaseModel, Field


class AdminLoginRequest(BaseModel):
    """Single-field password login payload for admin access."""

    crm_password: str = Field(..., min_length=1)


class AdminSessionResponse(BaseModel):
    """Active session metadata returned after login or session validation."""

    authenticated: bool = True
    expires_at: datetime
    expires_in_seconds: int


class AdminLogoutResponse(BaseModel):
    """Confirmation payload returned when logging out."""

    authenticated: bool = False
    message: str = "Signed out successfully."
