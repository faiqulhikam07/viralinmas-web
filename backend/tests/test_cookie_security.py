import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from fastapi.responses import JSONResponse
from app.core.config import settings

# A simple test app for cookie testing without database dependency
cookie_test_app = FastAPI()

@cookie_test_app.post("/login")
def login_endpoint(request: Request):
    response = JSONResponse(content={"message": "ok"})
    response.set_cookie(
        key="viralinmas_session",
        value="test_token_value_12345",
        httponly=True,
        secure=settings.app_env == "production",
        samesite="lax",
        max_age=12 * 60 * 60,
        path="/",
    )
    return response

def test_cookie_httponly_flag():
    """Cookie must have HttpOnly flag."""
    client = TestClient(cookie_test_app)
    response = client.post("/login")
    cookie_header = None
    for h in response.headers.get("Set-Cookie", "").split(", "):
        if "viralinmas_session" in h:
            cookie_header = h
            break
    assert cookie_header is not None
    assert "HttpOnly" in cookie_header

def test_cookie_samesite_flag():
    """Cookie must have SameSite=lax."""
    client = TestClient(cookie_test_app)
    response = client.post("/login")
    cookie_header = None
    for h in response.headers.get("Set-Cookie", "").split(", "):
        if "viralinmas_session" in h:
            cookie_header = h
            break
    assert cookie_header is not None
    assert "SameSite=lax" in cookie_header

def test_cookie_max_age_set():
    """Cookie must have max-age."""
    client = TestClient(cookie_test_app)
    response = client.post("/login")
    cookie_header = None
    for h in response.headers.get("Set-Cookie", "").split(", "):
        if "viralinmas_session" in h:
            cookie_header = h
            break
    assert cookie_header is not None
    assert "Max-Age" in cookie_header
    assert "43200" in cookie_header

def test_cookie_secure_flag_in_production(monkeypatch):
    """Cookie must have Secure flag in production."""
    monkeypatch.setattr(settings, "app_env", "production")
    client = TestClient(cookie_test_app)
    response = client.post("/login")
    cookie_header = None
    for h in response.headers.get("Set-Cookie", "").split(", "):
        if "viralinmas_session" in h:
            cookie_header = h
            break
    assert cookie_header is not None
    assert "Secure" in cookie_header

def test_cookie_secure_flag_absent_in_development(monkeypatch):
    """Cookie should NOT have Secure flag in development (HTTP only)."""
    monkeypatch.setattr(settings, "app_env", "development")
    client = TestClient(cookie_test_app)
    response = client.post("/login")
    cookie_header = None
    for h in response.headers.get("Set-Cookie", "").split(", "):
        if "viralinmas_session" in h:
            cookie_header = h
            break
    assert cookie_header is not None
    assert "Secure" not in cookie_header
