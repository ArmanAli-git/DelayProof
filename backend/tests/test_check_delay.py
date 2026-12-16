"""Input validation and system route tests for /api/check-delay."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


BASE_REQUEST = {
    "transport_type": "train",
    "transport_number": "12919",
    "source": "DADN",
    "destination": "SVDK",
    "journey_date": "2026-11-02",
    "scheduled_arrival": "11:50",
    "actual_arrival": "12:05",
}


def test_check_delay_rejects_invalid_date_before_provider_call():
    response = client.post("/api/check-delay", json={**BASE_REQUEST, "journey_date": "not-a-date"})
    assert response.status_code == 400
    assert "journey_date" in response.json()["detail"]


def test_check_delay_rejects_invalid_time_before_provider_call():
    response = client.post("/api/check-delay", json={**BASE_REQUEST, "scheduled_arrival": "25:99"})
    assert response.status_code == 400
    assert "scheduled_arrival" in response.json()["detail"]


def test_check_delay_rejects_empty_train_number_before_provider_call():
    response = client.post("/api/check-delay", json={**BASE_REQUEST, "transport_number": "  "})
    assert response.status_code == 400
    assert "transport_number" in response.json()["detail"]


def test_check_delay_rejects_missing_required_fields():
    payload = BASE_REQUEST.copy()
    del payload["actual_arrival"]
    response = client.post("/api/check-delay", json=payload)
    assert response.status_code == 400
    assert "actual_arrival" in response.json()["detail"]


def test_root_endpoint_is_available():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["status"] == "running"
    assert response.json()["docs"] == "/docs"


def test_health_endpoint_is_available():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_openapi_registers_delay_check_endpoint():
    response = client.get("/openapi.json")
    assert response.status_code == 200
    assert "post" in response.json()["paths"]["/api/check-delay"]
