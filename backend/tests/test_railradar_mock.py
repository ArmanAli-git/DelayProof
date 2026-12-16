"""RailRadar client and /api/check-delay contract tests.

External HTTP is mocked. The test data represents provider responses only and is
never presented as application data outside the test suite.
"""

import json
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest
import requests

from app.models import DelayRecord
from app.services.delay_service import calculate_delay, recalculate_record_delay
from app.services.railradar_client import RailRadarError, get_journey_timing
from tests.conftest import TestingSessionLocal, client


REQUEST = {
    "transport_type": "train",
    "transport_number": "12919",
    "source": "DADN",
    "destination": "SVDK",
    "journey_date": "2026-11-02",
    # Required by the current API schema, but RailRadar—not these fields—is the
    # source of evidence used by delay_service.check_delay_status.
    "scheduled_arrival": "11:50",
    "actual_arrival": "12:05",
}


def live_envelope(*, train_number="12919", start_date="2026-11-02", is_live=True,
                  source="DADN", destination="SVDK", provenance="observed",
                  actual_arrival="2026-11-02T12:05:00+05:30"):
    return {
        "success": True,
        "data": {
            "trainNumber": train_number,
            "startDate": start_date,
            "isLive": is_live,
            "status": "ARRIVED",
            "lastUpdatedAt": "2026-11-02T12:10:00+05:30",
            "route": [
                {"stationCode": source},
                {
                    "stationCode": destination,
                    "status": "ARRIVED",
                    "provenance": provenance,
                    "scheduledArrival": "2026-11-02T11:50:00+05:30",
                    "actualArrival": actual_arrival,
                    "arrivalDay": 1,
                },
            ],
        },
        "meta": {
            "traceId": "test-trace",
            "timestamp": "2026-11-02T12:10:00+05:30",
            "source": "live",
        },
    }


def mock_response(status_code=200, payload=None):
    response = MagicMock()
    response.status_code = status_code
    response.ok = 200 <= status_code < 300
    if isinstance(payload, Exception):
        response.json.side_effect = payload
    else:
        response.json.return_value = payload
    return response


def assert_railradar_error(expected_status, expected_code, **payload_overrides):
    envelope = live_envelope(**payload_overrides)
    with patch("app.services.railradar_client.requests.get", return_value=mock_response(payload=envelope)):
        with pytest.raises(RailRadarError) as raised:
            get_journey_timing("12919", "2026-11-02", "DADN", "SVDK")
    assert raised.value.status_code == expected_status
    assert raised.value.code == expected_code


@pytest.fixture(autouse=True)
def railradar_key(monkeypatch):
    monkeypatch.setenv("RAILRADAR_API_KEY", "test-key")


# RailRadar client: observed evidence and fail-closed validation.

def test_observed_live_arrival_returns_auditable_timing():
    response = mock_response(payload=live_envelope())
    with patch("app.services.railradar_client.requests.get", return_value=response) as get:
        timing = get_journey_timing("12919", "2026-11-02", "DADN", "SVDK")

    assert timing["scheduled_arrival"] == "2026-11-02T11:50:00+05:30"
    assert timing["actual_arrival"] == "2026-11-02T12:05:00+05:30"
    assert timing["audit"]["provider"] == "RailRadar"
    assert timing["audit"]["response"]["destination_stop"]["provenance"] == "observed"
    get.assert_called_once_with(
        "https://api.railradar.in/v1/trains/12919/live",
        params={"date": "2026-11-02", "authoritative": "true"},
        headers={"Authorization": "Bearer test-key"},
        timeout=10,
    )


def test_estimated_arrival_is_rejected():
    assert_railradar_error(422, "arrival_not_observed", provenance="estimated")


def test_incorrect_train_number_is_rejected():
    assert_railradar_error(422, "journey_not_verifiable", train_number="12345")


def test_station_mismatch_is_rejected():
    assert_railradar_error(422, "station_not_on_route", destination="WRONG")


def test_non_live_run_is_rejected():
    assert_railradar_error(422, "journey_not_live", is_live=False)


def test_missing_actual_arrival_is_rejected():
    envelope = live_envelope()
    del envelope["data"]["route"][1]["actualArrival"]
    with patch("app.services.railradar_client.requests.get", return_value=mock_response(payload=envelope)):
        with pytest.raises(RailRadarError) as raised:
            get_journey_timing("12919", "2026-11-02", "DADN", "SVDK")
    assert (raised.value.status_code, raised.value.code) == (422, "arrival_not_observed")


def test_upstream_unavailable_and_timeout_are_classified():
    with patch("app.services.railradar_client.requests.get", side_effect=requests.Timeout):
        with pytest.raises(RailRadarError) as timeout:
            get_journey_timing("12919", "2026-11-02", "DADN", "SVDK")
    assert (timeout.value.status_code, timeout.value.code) == (504, "railradar_timeout")

    with patch("app.services.railradar_client.requests.get", return_value=mock_response(status_code=503)):
        with pytest.raises(RailRadarError) as unavailable:
            get_journey_timing("12919", "2026-11-02", "DADN", "SVDK")
    assert (unavailable.value.status_code, unavailable.value.code) == (503, "railradar_unavailable")


# API layer: it persists only timing returned by the strict client.

@patch("app.services.delay_service.get_journey_timing")
def test_successful_verification_persists_structured_audit(mock_get_timing):
    mock_get_timing.return_value = {
        "scheduled_arrival": "2026-11-02T11:50:00+05:30",
        "actual_arrival": "2026-11-02T12:05:00+05:30",
        "audit": {"schema_version": 1, "provider": "RailRadar", "request": {"train_number": "12919"}},
    }

    result = client.post("/api/check-delay", json=REQUEST)

    assert result.status_code == 200
    assert result.json()["delay_minutes"] == 15
    assert result.json()["status"] == "verified"
    db = TestingSessionLocal()
    try:
        record = db.query(DelayRecord).filter(DelayRecord.id == result.json()["delay_id"]).one()
        audit = json.loads(record.reason)
        assert audit["provider"] == "RailRadar"
        assert audit["verified_delay"] == 15
        assert audit["status"] == "verified"
    finally:
        db.close()


# RailRadar reports delayArrival rounded to the nearest minute. Certificates must round
# the same way, otherwise the two sources disagree by up to a minute at the 10-minute gate.
@pytest.mark.parametrize(
    ("actual_arrival", "minutes", "status"),
    [
        ("20:41:56", 12, "verified"),  # 11m56s -> the "12" RailRadar displays
        ("20:39:40", 10, "verified"),  # 9m40s now crosses the gate, as RailRadar shows it
        ("20:39:20", 9, "on_time"),    # 9m20s stays below the gate
        ("20:30:20", 0, "on_time"),    # 20s late rounds down to zero
    ],
)
@patch("app.services.delay_service.get_journey_timing")
def test_delay_rounds_to_nearest_minute_matching_railradar(
    mock_get_timing, actual_arrival, minutes, status
):
    mock_get_timing.return_value = {
        "scheduled_arrival": "2026-11-02T20:30:00+05:30",
        "actual_arrival": f"2026-11-02T{actual_arrival}+05:30",
        "audit": {"schema_version": 1, "provider": "RailRadar"},
    }

    result = client.post("/api/check-delay", json=REQUEST)

    assert result.status_code == 200
    assert result.json()["delay_minutes"] == minutes
    assert result.json()["status"] == status


@pytest.mark.parametrize(
    ("status_code", "code"),
    [(422, "journey_not_verifiable"), (503, "railradar_unavailable"), (504, "railradar_timeout"), (502, "railradar_unexpected_response")],
)
@patch("app.services.delay_service.get_journey_timing")
def test_typed_railradar_errors_preserve_http_classification(mock_get_timing, status_code, code):
    mock_get_timing.side_effect = RailRadarError(status_code, code, "classified upstream failure")

    result = client.post("/api/check-delay", json=REQUEST)

    assert result.status_code == status_code
    assert result.json()["detail"] == {"code": code, "message": "classified upstream failure"}


# Regression tests for legacy time utilities. They do not participate in
# RailRadar evidence verification, but must preserve valid date handling.

def test_calculate_delay_handles_normal_and_midnight_arrivals():
    normal = calculate_delay("2026-11-02", "10:00", "10:45")
    assert normal[0:2] == (45, "verified")

    overnight = calculate_delay("2026-11-02", "22:00", "00:10")
    assert overnight[0:2] == (130, "verified")
    assert overnight[3].date().isoformat() == "2026-11-03"


def test_calculate_delay_rejects_invalid_or_ambiguous_early_arrivals():
    with pytest.raises(ValueError):
        calculate_delay("2026-11-02", "10:00", "08:00")
    with pytest.raises(ValueError):
        calculate_delay("not-a-date", "10:00", "10:45")


def test_recalculate_delay_handles_missing_timings_and_preserves_dates():
    missing = MagicMock(scheduled_time=None, actual_time=None, delay_minutes=13)
    assert recalculate_record_delay(missing) == 13

    record = MagicMock(
        scheduled_time=datetime(2026, 11, 2, 22, 0),
        actual_time=datetime(2026, 11, 3, 0, 10),
    )
    assert recalculate_record_delay(record) == 130
