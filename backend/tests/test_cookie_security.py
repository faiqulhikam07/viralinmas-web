from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.core.config import settings
from app.db.session import get_db
from app.main import app


def _login_response(monkeypatch, environment):
    monkeypatch.setattr(settings, "app_env", environment)
    admin = SimpleNamespace(id=7, username="synthetic-admin", role=SimpleNamespace(name="ADMIN"))
    result = (admin, "synthetic-session", datetime.now(timezone.utc))
    app.dependency_overrides[get_db] = lambda: object()
    try:
        with patch("app.api.v1.auth.login_admin", return_value=result):
            return TestClient(app, raise_server_exceptions=False).post(
                "/api/v1/auth/login",
                json={"username": "admin", "password": "password"},
            )
    finally:
        app.dependency_overrides.pop(get_db, None)


def _cookie_header(response):
    return response.headers["set-cookie"]


def test_real_auth_cookie_contract_in_production(monkeypatch):
    cookie = _cookie_header(_login_response(monkeypatch, "production"))
    assert "viralinmas_session=synthetic-session" in cookie
    assert "HttpOnly" in cookie
    assert "Secure" in cookie
    assert "SameSite=lax" in cookie
    assert "Max-Age=43200" in cookie
    assert "Path=/" in cookie


def test_real_auth_cookie_omits_secure_outside_production(monkeypatch):
    cookie = _cookie_header(_login_response(monkeypatch, "test"))
    assert "Secure" not in cookie
