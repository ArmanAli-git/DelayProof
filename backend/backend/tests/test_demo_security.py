"""Security and integration tests for DEMO_MODE, demo certificate distinguishability, and configuration errors."""

import os
import json
import pytest
from unittest.mock import patch
from app.services.railradar_client import get_journey_timing, RailRadarError
from tests.conftest import client, TestingSessionLocal
from app.models import DelayRecord, DelayCertificate


def test_demo_mode_false_no_api_key_raises_error(monkeypatch):
    monkeypatch.delenv("RAILRADAR_API_KEY", raising=False)
    monkeypatch.setenv("DEMO_MODE", "False")
    with pytest.raises(RailRadarError) as exc:
        get_journey_timing("12345", "2026-11-09", "SDAH", "NDLS")
    assert exc.value.status_code == 503
    assert exc.value.code == "railradar_not_configured"


def test_demo_mode_true_no_api_key_succeeds_with_demo_provenance(monkeypatch):
    monkeypatch.delenv("RAILRADAR_API_KEY", raising=False)
    monkeypatch.setenv("DEMO_MODE", "True")
    timing = get_journey_timing("12345", "2026-11-09", "SDAH", "NDLS")
    assert timing["audit"]["provider"] == "RailRadar-Demo"
    assert timing["audit"]["demo_mode"] is True
    assert timing["audit"]["response"]["destination_stop"]["provenance"] == "demo_mock"


def test_demo_mode_true_with_placeholder_api_key_uses_demo_mode(monkeypatch):
    monkeypatch.setenv("RAILRADAR_API_KEY", "your_railradar_api_key_here")
    monkeypatch.setenv("DEMO_MODE", "True")
    timing = get_journey_timing("12345", "2026-11-09", "SDAH", "NDLS")
    assert timing["audit"]["provider"] == "RailRadar-Demo"
    assert timing["audit"]["demo_mode"] is True


def test_demo_mode_false_with_placeholder_api_key_raises_error(monkeypatch):
    monkeypatch.setenv("RAILRADAR_API_KEY", "your_railradar_api_key_here")
    monkeypatch.setenv("DEMO_MODE", "False")
    with pytest.raises(RailRadarError) as exc:
        get_journey_timing("12345", "2026-11-09", "SDAH", "NDLS")
    assert exc.value.status_code == 503
    assert exc.value.code == "railradar_not_configured"


def test_demo_certificate_verification_distinction(monkeypatch):
    monkeypatch.delenv("RAILRADAR_API_KEY", raising=False)
    monkeypatch.setenv("DEMO_MODE", "True")

    # Check delay via demo mode
    check_res = client.post("/api/check-delay", json={
        "transport_type": "train",
        "transport_number": "DEMO-999",
        "source": "SDAH",
        "destination": "NDLS",
        "journey_date": "2026-11-09",
        "scheduled_arrival": "10:00",
        "actual_arrival": "10:45",
    })
    assert check_res.status_code == 200
    check_data = check_res.json()
    assert check_data["delay_minutes"] == 45

    # Issue certificate
    cert_res = client.post("/api/certificates", json={"delay_id": check_data["delay_id"], "passenger_name": "Demo User"})
    assert cert_res.status_code == 201
    cert_data = cert_res.json()
    cert_id = cert_data["certificate_id"]

    # Verify certificate endpoint
    verify_res = client.get(f"/api/verify/{cert_id}")
    assert verify_res.status_code == 200
    v_data = verify_res.json()
    assert v_data["valid"] is True
    assert v_data["status"] == "demo_verified"
    assert "demo / mock mode" in v_data["message"].lower()
    assert "not a genuine live railway-verified certificate" in v_data["message"].lower()

    # Verify database record
    db = TestingSessionLocal()
    try:
        cert_record = db.query(DelayCertificate).filter(DelayCertificate.certificate_id == cert_id).first()
        assert cert_record.status == "demo_verified"
        assert "RailRadar-Demo" in cert_record.reason
    finally:
        db.close()
