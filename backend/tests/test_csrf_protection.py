import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app


def _client(monkeypatch, *, production=True):
    monkeypatch.setattr(settings, "app_env", "production" if production else "test")
    return TestClient(app, raise_server_exceptions=False)


def test_actual_middleware_allows_exact_origin(monkeypatch):
    response = _client(monkeypatch).post(
        "/__csrf_probe__",
        headers={"origin": settings.frontend_origin},
    )
    assert response.status_code == 404


def test_actual_middleware_allows_referer_path(monkeypatch):
    response = _client(monkeypatch).post(
        "/__csrf_probe__",
        headers={"referer": f"{settings.frontend_origin}/admin?tab=one"},
    )
    assert response.status_code == 404


@pytest.mark.parametrize(
    "header",
    [
        {"origin": f"{settings.frontend_origin}.evil.test"},
        {"referer": f"{settings.frontend_origin}.evil.test/path"},
        {"origin": "https://unrelated.example"},
        {"origin": "not a url"},
        {"referer": "https://"},
    ],
)
def test_actual_middleware_rejects_invalid_sources_in_production(monkeypatch, header):
    response = _client(monkeypatch).post("/__csrf_probe__", headers=header)
    assert response.status_code == 403


def test_actual_middleware_allows_machine_request_without_source(monkeypatch):
    response = _client(monkeypatch).post("/__csrf_probe__")
    assert response.status_code == 404


def test_actual_middleware_does_not_filter_get(monkeypatch):
    response = _client(monkeypatch).get("/__csrf_probe__", headers={"origin": "not a url"})
    assert response.status_code == 404
