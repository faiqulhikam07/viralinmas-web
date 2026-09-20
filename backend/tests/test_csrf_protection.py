import pytest
from fastapi import FastAPI, Request, status
from fastapi.testclient import TestClient
from fastapi.responses import JSONResponse
from app.core.config import settings

# A simple test app for CSRF testing without database dependency
csrf_test_app = FastAPI()

@csrf_test_app.middleware("http")
async def csrf_test_middleware(request: Request, call_next):
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        origin = request.headers.get("origin")
        referer = request.headers.get("referer")

        allowed_origins = [settings.frontend_origin]
        if settings.csrf_allowed_origins:
            allowed_origins.extend([o.strip() for o in settings.csrf_allowed_origins.split(",") if o.strip()])

        if origin or referer:
            matched = False
            source = origin or referer
            for ao in allowed_origins:
                if source.startswith(ao):
                    matched = True
                    break
            if not matched and settings.app_env == "production":
                return JSONResponse(
                    status_code=status.HTTP_403_FORBIDDEN,
                    content={"detail": "CSRF validation failed: Invalid Origin/Referer."},
                )

    response = await call_next(request)
    return response

@csrf_test_app.post("/test")
def dummy_endpoint():
    return {"message": "success"}

def test_csrf_middleware_allows_valid_origin():
    client = TestClient(csrf_test_app)
    response = client.post(
        "/test",
        headers={"origin": settings.frontend_origin}
    )
    assert response.status_code == 200

def test_csrf_middleware_blocks_invalid_origin_in_production(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "production")
    client = TestClient(csrf_test_app)
    response = client.post(
        "/test",
        headers={"origin": "http://evil-site.com"}
    )
    assert response.status_code == 403
    assert "CSRF validation failed" in response.json()["detail"]

def test_csrf_middleware_blocks_invalid_referer_in_production(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "production")
    client = TestClient(csrf_test_app)
    response = client.post(
        "/test",
        headers={"referer": "http://evil-site.com/path"}
    )
    assert response.status_code == 403

def test_csrf_middleware_allows_no_origin_or_referer():
    client = TestClient(csrf_test_app)
    response = client.post("/test")
    assert response.status_code == 200
