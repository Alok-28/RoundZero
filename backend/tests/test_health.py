from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_liveness_reports_ok_without_database() -> None:
    response = client.get("/api/v1/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_returns_generic_unavailable_when_database_is_down(monkeypatch) -> None:
    from app.api import health

    monkeypatch.setattr(health, "database_is_ready", lambda: False)
    response = client.get("/api/v1/health/ready")

    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "database_unavailable"
