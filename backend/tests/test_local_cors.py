from fastapi.testclient import TestClient

from app.main import app


def test_local_preview_origins_are_allowed() -> None:
    client = TestClient(app)
    for origin in ("http://localhost:5173", "http://127.0.0.1:5173"):
        response = client.options(
            "/api/v1/interviews",
            headers={"Origin": origin, "Access-Control-Request-Method": "GET",
                     "Access-Control-Request-Headers": "authorization"},
        )
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == origin


def test_private_response_headers_and_foreign_origin() -> None:
    client = TestClient(app)
    response = client.get("/api/v1/progress")
    assert response.status_code == 401
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["x-request-id"]
    denied = client.options("/api/v1/interviews", headers={
        "Origin": "https://example.invalid", "Access-Control-Request-Method": "GET",
    })
    assert denied.status_code == 400
