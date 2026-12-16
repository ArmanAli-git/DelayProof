import os
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from app.models import DelayRecord, DelayCertificate
from app.services.qr_service import generate_qr_code_buffer
from tests.conftest import client, TestingSessionLocal


def setup_verified_delay_record(route: str = "CERT-TR-100", delay_mins: int = 55) -> int:
    """Helper to insert a verified delay record into the test database."""
    db = TestingSessionLocal()
    now = datetime.now()
    record = DelayRecord(
        transport_type="train",
        route_number=route,
        source="Sealdah",
        destination="New Delhi",
        scheduled_time=now,
        actual_time=now + timedelta(minutes=delay_mins),
        delay_minutes=delay_mins,
        status="verified",
        reason=f"Calculated status: verified (delay: {delay_mins} mins)",
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    rec_id = record.id
    db.close()
    return rec_id


def setup_on_time_delay_record(route: str = "CERT-BUS-100") -> int:
    """Helper to insert an on-time (unverified delay) record into the test database."""
    db = TestingSessionLocal()
    now = datetime.now()
    record = DelayRecord(
        transport_type="bus",
        route_number=route,
        source="Station A",
        destination="Station B",
        scheduled_time=now,
        actual_time=now,
        delay_minutes=0,
        status="on_time",
        reason="Calculated status: on_time",
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    rec_id = record.id
    db.close()
    return rec_id


def test_1_certificate_generation_with_valid_delay():
    """1. Test successful certificate generation for a valid, verified delay record."""
    delay_id = setup_verified_delay_record(route="CERT-TR-53", delay_mins=53)
    response = client.post(
        "/api/certificates",
        json={"delay_id": delay_id, "passenger_name": "John Doe"},
    )
    assert response.status_code == 201
    data = response.json()
    assert "certificate_id" in data
    assert data["certificate_id"].startswith("TDC-")
    assert data["status"] == "verified"
    assert data["transport_number"] == "CERT-TR-53"
    assert data["source"] == "Sealdah"
    assert data["destination"] == "New Delhi"
    assert data["delay_minutes"] == 53
    assert data["pdf_url"] == f"/api/certificates/{data['certificate_id']}/pdf"
    assert "verification_url" in data
    assert f"/api/verify/{data['certificate_id']}" in data["verification_url"]


def test_list_certificates_returns_actual_records_not_fabricated_state():
    """GET /api/certificates must return only issued certificates, not seeded inventory."""
    delay_id = setup_verified_delay_record(route="LIST-TR-101", delay_mins=40)
    client.post("/api/certificates", json={"delay_id": delay_id})

    response = client.get("/api/certificates", params={"limit": 1})
    assert response.status_code == 200
    body = response.json()
    # Response is a list of issued certificate records.
    assert isinstance(body, list)
    assert len(body) >= 1
    first = body[0]
    assert "certificate_id" in first
    assert first["transport_number"] == "LIST-TR-101"
    assert first["source"] == "Sealdah"
    assert first["destination"] == "New Delhi"


def test_2_certificate_generation_with_invalid_delay_id():
    """2. Test certificate generation rejection for non-existent delay ID (HTTP 404)."""
    response = client.post(
        "/api/certificates",
        json={"delay_id": 999999},
    )
    assert response.status_code == 404
    data = response.json()
    assert "not exist" in data["detail"].lower() or "not found" in data["detail"].lower()


def test_3_certificate_generation_for_unverified_delay():
    """3. Test certificate generation rejection for unverified / on-time delay (HTTP 400)."""
    delay_id = setup_on_time_delay_record(route="CERT-BUS-ONTIME")
    response = client.post(
        "/api/certificates",
        json={"delay_id": delay_id},
    )
    assert response.status_code == 400
    data = response.json()
    assert "not eligible" in data["detail"].lower()
    assert "at least 10 minutes" in data["detail"].lower()


def test_4_certificate_id_uniqueness():
    """4. Test that multiple generated certificates each have a distinct, unique certificate ID."""
    id1 = setup_verified_delay_record(route="EXP-UNIQ-01", delay_mins=30)
    id2 = setup_verified_delay_record(route="EXP-UNIQ-02", delay_mins=45)

    r1 = client.post("/api/certificates", json={"delay_id": id1})
    r2 = client.post("/api/certificates", json={"delay_id": id2})

    assert r1.status_code == 201
    assert r2.status_code == 201

    cert_id_1 = r1.json()["certificate_id"]
    cert_id_2 = r2.json()["certificate_id"]

    assert cert_id_1 != cert_id_2
    assert cert_id_1.startswith("TDC-")
    assert cert_id_2.startswith("TDC-")


def test_5_pdf_file_creation():
    """5. Test that the PDF certificate file is actually created on disk and is a valid PDF."""
    delay_id = setup_verified_delay_record(route="PDF-TEST-99", delay_mins=40)
    res = client.post("/api/certificates", json={"delay_id": delay_id})
    assert res.status_code == 201
    cert_id = res.json()["certificate_id"]

    db = TestingSessionLocal()
    cert = db.query(DelayCertificate).filter(DelayCertificate.certificate_id == cert_id).first()
    assert cert is not None
    assert cert.pdf_path is not None

    pdf_file = Path(cert.pdf_path)
    assert pdf_file.exists(), f"Expected PDF file at {pdf_file} to exist"
    assert pdf_file.stat().st_size > 500, "PDF file should not be empty"

    # Check PDF magic bytes header
    with open(pdf_file, "rb") as f:
        header = f.read(5)
        assert header == b"%PDF-", f"Expected PDF header %PDF-, got {header}"
    db.close()


def test_6_qr_code_creation():
    """6. Test standalone QR code generation buffer creation."""
    test_url = "http://127.0.0.1:8000/api/verify/TDC-2026-000001"
    qr_buf = generate_qr_code_buffer(test_url)
    assert qr_buf is not None
    content = qr_buf.getvalue()
    assert len(content) > 100
    # Check PNG magic bytes
    assert content.startswith(b"\x89PNG\r\n\x1a\n")


def test_7_certificate_information_endpoint():
    """7. Test GET /api/certificates/{certificate_id} returns accurate certificate details."""
    delay_id = setup_verified_delay_record(route="INFO-101", delay_mins=60)
    create_res = client.post("/api/certificates", json={"delay_id": delay_id})
    assert create_res.status_code == 201
    cert_id = create_res.json()["certificate_id"]

    info_res = client.get(f"/api/certificates/{cert_id}")
    assert info_res.status_code == 200
    data = info_res.json()
    assert data["certificate_id"] == cert_id
    assert data["status"] == "verified"
    assert data["transport_number"] == "INFO-101"
    assert data["source"] == "Sealdah"
    assert data["destination"] == "New Delhi"
    assert data["delay_minutes"] == 60
    assert "issued_at" in data
    assert data["pdf_url"] == f"/api/certificates/{cert_id}/pdf"


def test_8_pdf_download_endpoint():
    """8. Test GET /api/certificates/{certificate_id}/pdf streams valid PDF file content."""
    delay_id = setup_verified_delay_record(route="DL-500", delay_mins=35)
    create_res = client.post("/api/certificates", json={"delay_id": delay_id})
    assert create_res.status_code == 201
    cert_id = create_res.json()["certificate_id"]

    pdf_res = client.get(f"/api/certificates/{cert_id}/pdf")
    assert pdf_res.status_code == 200
    assert "application/pdf" in pdf_res.headers["content-type"]
    assert pdf_res.content.startswith(b"%PDF-")


def test_9_certificate_verification_endpoint():
    """9. Test GET /api/verify/{certificate_id} confirms valid certificate."""
    delay_id = setup_verified_delay_record(route="VERIFY-888", delay_mins=70)
    create_res = client.post("/api/certificates", json={"delay_id": delay_id})
    assert create_res.status_code == 201
    cert_id = create_res.json()["certificate_id"]

    v_res = client.get(f"/api/verify/{cert_id}")
    assert v_res.status_code == 200
    data = v_res.json()
    assert data["valid"] is True
    assert data["certificate_id"] == cert_id
    assert data["status"] == "verified"
    assert data["transport_number"] == "VERIFY-888"
    assert data["source"] == "Sealdah"
    assert data["destination"] == "New Delhi"
    assert data["delay_minutes"] == 70
    assert "valid and verified" in data["message"].lower()


def test_10_invalid_certificate_verification():
    """10. Test GET /api/verify/{invalid_id} returns HTTP 404 and valid=False."""
    v_res = client.get("/api/verify/TDC-NONEXISTENT-999")
    assert v_res.status_code == 404
    data = v_res.json()
    assert data["valid"] is False
    assert "not found" in data["message"].lower()


def test_swagger_openapi_paths():
    """Test that all required endpoints are documented in Swagger/OpenAPI."""
    res = client.get("/openapi.json")
    assert res.status_code == 200
    paths = res.json()["paths"]

    assert "/api/check-delay" in paths
    assert "post" in paths["/api/check-delay"]

    assert "/api/certificates" in paths
    assert "post" in paths["/api/certificates"]

    assert "/api/certificates/{certificate_id}" in paths
    assert "get" in paths["/api/certificates/{certificate_id}"]

    assert "/api/certificates/{certificate_id}/pdf" in paths
    assert "get" in paths["/api/certificates/{certificate_id}/pdf"]

    assert "/api/verify/{certificate_id}" in paths
    assert "get" in paths["/api/verify/{certificate_id}"]


@patch("app.services.delay_service.get_journey_timing")
def test_11_complete_end_to_end_flow(mock_get_timing):
    """Observed RailRadar evidence -> delay -> PDF/QR certificate -> verification."""
    mock_get_timing.return_value = {
        "scheduled_arrival": "2026-08-18T09:00:00+05:30",
        "actual_arrival": "2026-08-18T09:53:00+05:30",
        "audit": {"schema_version": 1, "provider": "RailRadar"},
    }
    check_res = client.post(
        "/api/check-delay",
        json={
            "transport_type": "train",
            "transport_number": "E2E-12345",
            "source": "SDAH",
            "destination": "NDLS",
            "journey_date": "2026-08-18",
            "scheduled_arrival": "09:00",
            "actual_arrival": "09:53",
        },
    )
    assert check_res.status_code == 200
    check_data = check_res.json()
    assert check_data["status"] == "verified"
    assert check_data["delay_minutes"] == 53

    cert_res = client.post(
        "/api/certificates",
        json={"delay_id": check_data["delay_id"], "passenger_name": "Rajesh Kumar"},
    )
    assert cert_res.status_code == 201
    cert_data = cert_res.json()
    cert_id = cert_data["certificate_id"]
    assert cert_id.startswith("TDC-")
    assert cert_data["delay_minutes"] == 53
    assert cert_data["status"] == "verified"

    info_res = client.get(f"/api/certificates/{cert_id}")
    assert info_res.status_code == 200
    info_data = info_res.json()
    assert info_data["certificate_id"] == cert_id
    assert info_data["transport_number"] == "E2E-12345"
    assert info_data["source"] == "SDAH"
    assert info_data["destination"] == "NDLS"
    assert info_data["delay_minutes"] == 53

    pdf_res = client.get(f"/api/certificates/{cert_id}/pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF-")

    verify_res = client.get(f"/api/verify/{cert_id}")
    assert verify_res.status_code == 200
    verify_data = verify_res.json()
    assert verify_data["valid"] is True
    assert verify_data["certificate_id"] == cert_id
    assert verify_data["status"] == "verified"
    assert verify_data["transport_number"] == "E2E-12345"
    assert verify_data["source"] == "SDAH"
    assert verify_data["destination"] == "NDLS"
    assert verify_data["delay_minutes"] == 53
    assert "valid and verified" in verify_data["message"].lower()

