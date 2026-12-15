from fastapi.testclient import TestClient

from pagerless_lab.core.config import LabSettings
from pagerless_lab.main import create_app


def _client() -> TestClient:
    return TestClient(create_app(LabSettings(env="test", service_version="abc123")))


def test_health_returns_ok_envelope_with_version() -> None:
    response = _client().get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "data": {"status": "ok", "version": "abc123"},
        "meta": {},
        "error": None,
    }


def test_correlation_id_is_echoed_back() -> None:
    response = _client().get("/health", headers={"X-Correlation-Id": "req-1"})

    assert response.headers["X-Correlation-Id"] == "req-1"


def test_unknown_route_is_404() -> None:
    assert _client().get("/nope").status_code == 404
