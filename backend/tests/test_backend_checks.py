"""Focused API-contract checks using the shared test database fixture.

This module intentionally does not define another SQLAlchemy engine or application
override: a second override makes requests and test assertions use different data.
"""

from unittest.mock import patch

from app.services.railradar_client import RailRadarError
from tests.conftest import client


REQUEST = {
    "transport_type": "train",
    "transport_number": "12345",
    "source": "DADN",
    "destination": "SVDK",
    "journey_date": "2026-11-02",
    "scheduled_arrival": "10:00",
    "actual_arrival": "10:45",
}


@patch("app.services.delay_service.get_journey_timing")
def test_check_delay_success(mock_get_timing):
    mock_get_timing.return_value = {
        "scheduled_arrival": "2026-11-02T10:00:00+05:30",
        "actual_arrival": "2026-11-02T10:45:00+05:30",
        "audit": {"schema_version": 1, "provider": "RailRadar"},
    }

    response = client.post("/api/check-delay", json=REQUEST)

    assert response.status_code == 200
    data = response.json()
    assert data["delay_minutes"] == 45
    assert data["status"] == "verified"


@patch("app.services.delay_service.get_journey_timing")
def test_check_delay_unverifiable(mock_get_timing):
    mock_get_timing.side_effect = RailRadarError(
        422, "journey_not_verifiable", "Live evidence is unavailable for this journey."
    )

    response = client.post("/api/check-delay", json=REQUEST)

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "journey_not_verifiable"


def test_check_delay_invalid_input():
    response = client.post("/api/check-delay", json={**REQUEST, "transport_number": ""})
    assert response.status_code == 400
