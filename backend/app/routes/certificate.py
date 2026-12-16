import os
import logging
from pathlib import Path
from typing import Union
from fastapi import APIRouter, Depends, HTTPException, status, Response
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import (
    CertificateIssueRequest,
    CertificateCreate,
    CertificateResponse,
    CertificateInfoResponse,
    CertificateListItemResponse,
)
from app.services import certificate_service

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Certificates"])


@router.post(
    "/certificates",
    response_model=CertificateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate a verified delay certificate PDF & QR code",
    description=(
        "Issues a verified transport delay certificate for an authenticated delay record. "
        "Generates a unique Certificate ID, QR verification code, and ReportLab PDF document."
    ),
)
def create_certificate(
    payload: Union[CertificateIssueRequest, CertificateCreate],
    db: Session = Depends(get_db),
):
    """
    Issue a new delay certificate from a verified transport delay record.
    Accepts: { "delay_id": 1 } (or legacy certificate payload).
    """
    try:
        # Check if request has delay_id (primary path)
        if isinstance(payload, CertificateIssueRequest) or hasattr(payload, "delay_id") and payload.delay_id is not None:
            cert = certificate_service.issue_delay_certificate(
                db=db,
                delay_id=payload.delay_id,
                passenger_name=getattr(payload, "passenger_name", None),
                passenger_email=getattr(payload, "passenger_email", None),
            )
        else:
            # Fallback for direct certificate creation
            cert = certificate_service.issue_certificate(db, payload)

        pdf_url = f"/api/certificates/{cert.certificate_id}/pdf"
        verification_url = f"{certificate_service.VERIFICATION_BASE_URL.rstrip('/')}/api/verify/{cert.certificate_id}"

        return CertificateResponse(
            certificate_id=cert.certificate_id,
            delay_id=cert.delay_id,
            status=cert.status,
            transport_type=cert.transport_type,
            transport_number=cert.route_number,
            source=cert.source,
            destination=cert.destination,
            journey_date=cert.journey_date,
            scheduled_arrival=cert.scheduled_time.strftime("%I:%M %p") if cert.scheduled_time else None,
            actual_arrival=cert.actual_time.strftime("%I:%M %p") if cert.actual_time else None,
            delay_minutes=cert.delay_minutes,
            issued_at=cert.issued_at,
            pdf_url=pdf_url,
            verification_url=verification_url,
            # Legacy compatibility fields
            id=cert.id,
            certificate_code=cert.certificate_id,
            passenger_name=cert.passenger_name,
            passenger_email=cert.passenger_email,
            route_number=cert.route_number,
            reason=cert.reason,
            issue_date=cert.issued_at,
            is_valid=cert.is_valid,
        )

    except LookupError as e:
        logger.warning(f"Certificate issuance failed - delay not found: {e}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )
    except ValueError as e:
        logger.warning(f"Certificate issuance failed - validation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except Exception as e:
        logger.error(f"Unexpected error issuing certificate: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to issue delay certificate: {str(e)}",
        )


@router.get(
    "/certificates/{certificate_id}",
    response_model=CertificateInfoResponse,
    status_code=status.HTTP_200_OK,
    summary="Get certificate information by Certificate ID",
    description="Retrieve verified metadata for an issued certificate including route details, delay duration, and PDF link.",
)
def get_certificate_info(certificate_id: str, db: Session = Depends(get_db)):
    """
    Retrieve certificate summary information.
    """
    cert = certificate_service.get_certificate_by_id(db, certificate_id)
    if not cert:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Certificate with ID '{certificate_id}' was not found.",
        )

    return CertificateInfoResponse(
        certificate_id=cert.certificate_id,
        status=cert.status,
        transport_number=cert.route_number,
        source=cert.source,
        destination=cert.destination,
        delay_minutes=cert.delay_minutes,
        issued_at=cert.issued_at,
        pdf_url=f"/api/certificates/{cert.certificate_id}/pdf",
    )


@router.get(
    "/certificates",
    response_model=list[CertificateListItemResponse],
    summary="List certificates",
    description="Retrieve a paginated list of issued delay certificates.",
)
def list_certificates(skip: int = 0, limit: int = 50, db: Session = Depends(get_db)):
    """Return frontend-safe certificate summaries ordered by issue date descending."""
    certificates = certificate_service.list_certificates(db, skip=skip, limit=limit)
    return [
        CertificateListItemResponse(
            certificate_id=cert.certificate_id,
            passenger_name=cert.passenger_name,
            transport_number=cert.route_number,
            source=cert.source,
            destination=cert.destination,
            journey_date=cert.journey_date,
            delay_minutes=cert.delay_minutes,
            status=cert.status,
            issued_at=cert.issued_at,
            pdf_url=f"/api/certificates/{cert.certificate_id}/pdf",
        )
        for cert in certificates
    ]


@router.get(
    "/certificates/{certificate_id}/pdf",
    status_code=status.HTTP_200_OK,
    summary="Download delay certificate PDF",
    description="Download or stream the generated PDF delay certificate file.",
    response_class=FileResponse,
)
def download_certificate_pdf(certificate_id: str, db: Session = Depends(get_db)):
    """
    Fetch and return the PDF file for a given certificate.
    """
    cert = certificate_service.get_certificate_by_id(db, certificate_id)
    if not cert:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Certificate with ID '{certificate_id}' was not found in the database.",
        )

    if not cert.pdf_path or not Path(cert.pdf_path).exists():
        logger.error(f"PDF file for certificate {certificate_id} missing at path '{cert.pdf_path}'")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"PDF certificate file for '{certificate_id}' was not found on the server storage.",
        )

    return FileResponse(
        path=cert.pdf_path,
        media_type="application/pdf",
        filename=f"{cert.certificate_id}.pdf",
    )
