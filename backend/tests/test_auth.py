import time

from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.security import (
    InvalidSessionError,
    create_session_token,
    verify_session_token,
)
from app.main import app


def test_health_is_public_and_crm_routes_require_auth():
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/api/v1/interactions").status_code == 401
        assert (
            client.post("/api/v1/agent/chat", json={"message": "Hello"}).status_code
            == 401
        )
        assert client.get("/api/v1/auth/session").status_code == 401


def test_login_returns_503_when_crm_password_missing(monkeypatch):
    monkeypatch.setattr(settings, "CRM_PASSWORD", "")
    with TestClient(app) as client:
        resp = client.post("/api/v1/auth/login", json={"crm_password": "secret"})
    assert resp.status_code == 503
    assert "CRM_PASSWORD" in resp.json()["detail"]


def test_login_session_cookie_and_logout_flow(monkeypatch):
    monkeypatch.setattr(settings, "CRM_PASSWORD", "super-strong-crm-pass")
    monkeypatch.setattr(settings, "SESSION_SECRET_KEY", "test-hmac-secret-key")
    monkeypatch.setattr(settings, "SESSION_EXPIRE_MINUTES", 30)

    with TestClient(app) as client:
        bad = client.post("/api/v1/auth/login", json={"crm_password": "wrong"})
        assert bad.status_code == 401

        good = client.post(
            "/api/v1/auth/login", json={"crm_password": "super-strong-crm-pass"}
        )
        assert good.status_code == 200
        body = good.json()
        assert body["authenticated"] is True
        assert 1790 <= body["expires_in_seconds"] <= 1800

        set_cookie = good.headers.get("set-cookie", "").lower()
        assert "httponly" in set_cookie
        assert "max-age=1800" in set_cookie

        session_check = client.get("/api/v1/auth/session")
        assert session_check.status_code == 200
        assert session_check.json()["authenticated"] is True

        logout_resp = client.post("/api/v1/auth/logout")
        assert logout_resp.status_code == 200
        assert logout_resp.json()["authenticated"] is False

        assert client.get("/api/v1/auth/session").status_code == 401


def test_expired_and_tampered_tokens_are_rejected(monkeypatch):
    monkeypatch.setattr(settings, "SESSION_SECRET_KEY", "test-hmac-secret-key")
    monkeypatch.setattr(settings, "SESSION_EXPIRE_MINUTES", 30)

    token, _expires_at = create_session_token()
    assert verify_session_token(token)["sub"] == "admin"

    # Tampered signature must fail.
    payload_part, sig_part = token.split(".")
    bad_sig = ("A" if sig_part[0] != "A" else "B") + sig_part[1:]
    try:
        verify_session_token(f"{payload_part}.{bad_sig}")
        raise AssertionError("Tampered token should raise InvalidSessionError")
    except InvalidSessionError:
        pass

    # Expired token (simulated clock moved past 30 minutes) must fail.
    real_time = time.time
    monkeypatch.setattr(time, "time", lambda: real_time() + 1801)
    try:
        verify_session_token(token)
        raise AssertionError("Expired token should raise InvalidSessionError")
    except InvalidSessionError as exc:
        assert "expired" in str(exc).lower()
