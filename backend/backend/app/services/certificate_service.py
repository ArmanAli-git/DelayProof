import os
import secrets
import logging
from datetime import datetime, timezone
from typing import Optional, Dict, Any, Tuple, List
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models import DelayCertificate, DelayRecord
from app.schemas import CertificateCreate, VerificationResponse, CertificateResponse
from app.services.qr_service import generate_qr_code_buffer
from app.services.pdf_service import generate_certificate_pdf, CERTIFICATES_DIR

logger = logging.getLogger(__name__)

# Base verification URL from environment variable
VERIFICATION_BASE_URL = os.getenv("VERIFICATION_BASE_URL", "http://127.0.0.1:8000")


def generate_unique_certificate_id(db: Session, year: Optional[int] = None) -> str:
    """
    Generate a guaranteed unique Certificate ID.
    Format: TDC-YYYY-NNNNNN (e.g. TDC-2026-000001)
    """
    if year is None:
        year = datetime.now(timezone.utc).year
    
    prefix = f"TDC-{year}-"
    
    # Query database for the latest certificate matching this year's prefix
    latest_cert = (
        db.query(DelayCertificate)
        .filter(DelayCertificate.certificate_id.like(f"{prefix}%"))
        .order_by(DelayCertificate.id.desc())
        .first()
    )

    if latest_cert and latest_cert.certificate_id:
        try:
            seq_part = latest_cert.certificate_id.split("-")[-1]
            next_seq = int(seq_part) + 1
        except (ValueError, IndexError):
            count = db.query(DelayCertificate).filter(DelayCertificate.certificate_id.like(f"{prefix}%")).count()
            next_seq = count + 1
    else:
        count = db.query(DelayCertificate).filter(DelayCertificate.certificate_id.like(f"{prefix}%")).count()
        next_seq = count + 1

    candidate_id = f"{prefix}{next_seq:06d}"

    # Collision loop safety guard
    while db.query(DelayCertificate).filter(DelayCertificate.certificate_id == candidate_id).first() is not None:
        next_seq += 1
        candidate_id = f"{prefix}{next_seq:06d}"

    return candidate_id


def issue_delay_certificate(
    db: Session,
    delay_id: int,
    passenger_name: Optional[str] = None,
    passenger_email: Optional[str] = None,
) -> DelayCertificate:
    """
    Complete certificate generation flow:
    1. Find the corresponding verified transport delay record.
    2. Validate that the delay exists and is verified.
    3. Generate a unique Certificate ID (e.g. TDC-2026-000001).
    4. Generate a secure verification token / hash.
    5. Generate a QR code for verification.
    6. Generate a professional PDF delay certificate.
    7. Save the certificate record in PostgreSQL.
    8. Return the certificate entity.
    """
    # 1. Look up DelayRecord
    delay_record = db.query(DelayRecord).filter(DelayRecord.id == delay_id).first()
    if not delay_record:
        logger.warning(f"Attempted to issue certificate for non-existent delay ID: {delay_id}")
        raise LookupError(f"Delay record with ID {delay_id} does not exist.")

    # 2. Check verification status
    status_lower = (delay_record.status or "").strip().lower()
    if status_lower != "verified" or delay_record.delay_minutes < 10:
        logger.warning(
            f"Attempted to issue certificate for ineligible delay ID {delay_id} (status: {delay_record.status}, delay: {delay_record.delay_minutes}m)"
        )
        raise ValueError(
            f"Cannot issue certificate: Transport delay with ID {delay_id} is not eligible "
            f"(status='{delay_record.status}', delay={delay_record.delay_minutes} mins). "
            f"Only RailRadar-verified delays of at least 10 minutes can receive a certificate."
        )

    # 3. Generate unique certificate ID
    cert_year = delay_record.scheduled_time.year if delay_record.scheduled_time else datetime.now(timezone.utc).year
    cert_id = generate_unique_certificate_id(db, year=cert_year)

    # 4. Generate secure verification token / hash
    verification_code = secrets.token_hex(16)

    # 5. Build verification URL
    base_url = os.getenv("VERIFICATION_BASE_URL", VERIFICATION_BASE_URL).rstrip("/")
    verification_url = f"{base_url}/api/verify/{cert_id}"

    # Format journey details
    j_date_str = delay_record.scheduled_time.strftime("%Y-%m-%d") if delay_record.scheduled_time else datetime.now(timezone.utc).strftime("%Y-%m-%d")
    sched_arrival_str = delay_record.scheduled_time.strftime("%I:%M %p") if delay_record.scheduled_time else "N/A"
    actual_arrival_str = delay_record.actual_time.strftime("%I:%M %p") if delay_record.actual_time else "N/A"

    is_demo = "RailRadar-Demo" in (delay_record.reason or "") or "demo_mode" in (delay_record.reason or "")
    cert_status = "demo_verified" if is_demo else "verified"

    cert_data_for_pdf = {
        "certificate_id": cert_id,
        "passenger_name": passenger_name or "Valued Passenger",
        "transport_type": delay_record.transport_type,
        "transport_number": delay_record.route_number,
        "source": delay_record.source,
        "destination": delay_record.destination,
        "journey_date": j_date_str,
        "scheduled_arrival": sched_arrival_str,
        "actual_arrival": actual_arrival_str,
        "delay_minutes": delay_record.delay_minutes,
        "status": cert_status,
        "issued_at": datetime.now(timezone.utc),
        "verification_code": verification_code,
        "verification_url": verification_url,
        "reason": delay_record.reason,
    }

    # 6. Generate QR code buffer
    qr_buffer = generate_qr_code_buffer(verification_url)

    # 7. Generate PDF Certificate
    pdf_file_path = generate_certificate_pdf(cert_data_for_pdf, qr_buffer)

    # 8. Save Certificate Record into DB
    certificate = DelayCertificate(
        certificate_id=cert_id,
        delay_id=delay_record.id,
        passenger_name=passenger_name or "Valued Passenger",
        passenger_email=passenger_email,
        transport_type=delay_record.transport_type,
        route_number=delay_record.route_number,
        source=delay_record.source,
        destination=delay_record.destination,
        scheduled_time=delay_record.scheduled_time,
        actual_time=delay_record.actual_time,
        journey_date=j_date_str,
        delay_minutes=delay_record.delay_minutes,
        status=cert_status,
        reason=delay_record.reason,
        verification_code=verification_code,
        pdf_path=pdf_file_path,
        issued_at=datetime.now(timezone.utc),
        is_valid=True,
    )
    db.add(certificate)
    db.commit()
    db.refresh(certificate)

    logger.info(
        f"Issued delay certificate {cert_id} for delay record ID {delay_id} ({delay_record.route_number})"
    )
    return certificate


def get_certificate_by_id(db: Session, certificate_id: str) -> Optional[DelayCertificate]:
    """
    Retrieve certificate record by its unique Certificate ID (e.g. TDC-2026-000001).
    """
    clean_id = certificate_id.strip().upper()
    return (
        db.query(DelayCertificate)
        .filter(func.upper(DelayCertificate.certificate_id) == clean_id)
        .first()
    )


def verify_certificate_by_id(db: Session, certificate_id: str) -> Tuple[bool, Dict[str, Any], int]:
    """
    Verify certificate authenticity and validity.
    Returns: (is_valid, response_dict, http_status_code)
    """
    clean_id = certificate_id.strip().upper()
    cert = get_certificate_by_id(db, clean_id)

    if not cert:
        return False, {
            "valid": False,
            "message": "Certificate not found.",
        }, 404

    is_demo = "RailRadar-Demo" in (cert.reason or "") or "demo_mode" in (cert.reason or "") or cert.status.lower() == "demo_verified"
    cert_status = "demo_verified" if is_demo else "verified"
    message = (
        "Certificate is valid (DEMO / MOCK MODE — not a genuine live railway-verified certificate)."
        if is_demo
        else "Certificate is valid and verified."
    )

    if not cert.is_valid or (cert.status.lower() not in ("verified", "demo_verified")):
        return False, {
            "valid": False,
            "certificate_id": cert.certificate_id,
            "status": cert.status,
            "transport_number": cert.route_number,
            "source": cert.source,
            "destination": cert.destination,
            "delay_minutes": cert.delay_minutes,
            "message": "Certificate is marked as invalid or has been revoked.",
        }, 200

    return True, {
        "valid": True,
        "certificate_id": cert.certificate_id,
        "status": cert_status,
        "transport_number": cert.route_number,
        "source": cert.source,
        "destination": cert.destination,
        "delay_minutes": cert.delay_minutes,
        "message": message,
    }, 200


def list_certificates(db: Session, skip: int = 0, limit: int = 50) -> List[DelayCertificate]:
    """
    Retrieve a list of issued certificates with pagination, ordered by issued date descending.
    """
    return (
        db.query(DelayCertificate)
        .order_by(DelayCertificate.issued_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )

def issue_certificate(db: Session, cert_data: CertificateCreate) -> DelayCertificate:
    """Legacy helper for existing routes if called directly."""
    cert_id = generate_unique_certificate_id(db)
    verification_code = secrets.token_hex(16)
    base_url = os.getenv("VERIFICATION_BASE_URL", VERIFICATION_BASE_URL).rstrip("/")
    verification_url = f"{base_url}/api/verify/{cert_id}"

    cert_data_for_pdf = {
        "certificate_id": cert_id,
        "passenger_name": cert_data.passenger_name,
        "transport_type": cert_data.transport_type,
        "transport_number": cert_data.route_number,
        "source": cert_data.source or "N/A",
        "destination": cert_data.destination or "N/A",
        "journey_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "scheduled_arrival": "N/A",
        "actual_arrival": "N/A",
        "delay_minutes": cert_data.delay_minutes,
        "status": "verified",
        "issued_at": datetime.now(timezone.utc),
        "verification_code": verification_code,
        "verification_url": verification_url,
    }
    qr_buffer = generate_qr_code_buffer(verification_url)
    pdf_file_path = generate_certificate_pdf(cert_data_for_pdf, qr_buffer)

    certificate = DelayCertificate(
        certificate_id=cert_id,
        passenger_name=cert_data.passenger_name,
        passenger_email=cert_data.passenger_email,
        transport_type=cert_data.transport_type,
        route_number=cert_data.route_number,
        source=cert_data.source or "N/A",
        destination=cert_data.destination or "N/A",
        delay_minutes=cert_data.delay_minutes,
        reason=cert_data.reason,
        verification_code=verification_code,
        pdf_path=pdf_file_path,
        issued_at=datetime.now(timezone.utc),
        is_valid=True,
    )
    db.add(certificate)
    db.commit()
    db.refresh(certificate)
    return certificate


def verify_certificate_code(db: Session, code: str) -> VerificationResponse:
    valid, res_dict, status_code = verify_certificate_by_id(db, code)
    if not valid and status_code == 404:
        return VerificationResponse(
            valid=False,
            certificate_code=code,
            message=res_dict["message"],
            certificate=None,
        )
    cert = get_certificate_by_id(db, code)
    return VerificationResponse(
        valid=valid,
        certificate_id=res_dict.get("certificate_id"),
        status=res_dict.get("status"),
        transport_number=res_dict.get("transport_number"),
        source=res_dict.get("source"),
        destination=res_dict.get("destination"),
        delay_minutes=res_dict.get("delay_minutes"),
        message=res_dict["message"],
        certificate_code=res_dict.get("certificate_id"),
        is_valid=valid,
        certificate=CertificateResponse.model_validate(cert) if cert else None,
    )
