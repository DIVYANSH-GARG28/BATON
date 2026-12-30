from fastapi.testclient import TestClient

from app.main import app


def test_health_endpoint_when_db_unavailable(monkeypatch):
    monkeypatch.setattr("app.main.check_db_health", lambda: (False, "connection refused"))
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 503
    assert resp.json()["status"] == "degraded"
    assert resp.json()["database"] == "unavailable"


def test_health_endpoint_when_db_connected(monkeypatch):
    monkeypatch.setattr("app.main.check_db_health", lambda: (True, None))
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "database": "connected"}
