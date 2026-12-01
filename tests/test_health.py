from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_ok():
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["app"] == "JobReady AI"


def test_health_never_leaks_secrets():
    body = client.get("/health").json()
    assert "gemini_api_key" not in body
    assert "groq_api_key" not in body


def test_request_id_header_present():
    response = client.get("/health")
    assert len(response.headers["X-Request-ID"]) == 8