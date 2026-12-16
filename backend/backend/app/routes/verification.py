import logging
from fastapi import APIRouter, Depends, status, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import VerificationRequest, VerificationResponse
from app.services import certificate_service

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Verification"])


@router.get(
    "/verify/{certificate_id}",
    response_model=VerificationResponse,
    status_code=status.HTTP_200_OK,
    summary="Verify certificate authenticity by Certificate ID",
    description="Validates a digital transport delay certificate and returns verified journey details.",
    responses={
        200: {
            "description": "Certificate verified or verification completed.",
            "model": VerificationResponse,
        },
        404: {
            "description": "Certificate not found.",
            "model": VerificationResponse,
        },
    },
)
def verify_certificate_endpoint(certificate_id: str, db: Session = Depends(get_db)):
    """
    Public verification endpoint accessed by users / QR code scans.
    Returns verified delay parameters if valid, or 404 with error message if not found.
    """
    valid, res_dict, status_code = certificate_service.verify_certificate_by_id(db, certificate_id)
    
    if not valid and status_code == 404:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content=res_dict,
        )

    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content=res_dict,
    )


@router.post(
    "/verify",
    response_model=VerificationResponse,
    status_code=status.HTTP_200_OK,
    summary="Verify a certificate code via POST request",
    description="Validate if a given transport delay certificate is authentic, active, or revoked.",
)
def verify_certificate_post(payload: VerificationRequest, db: Session = Depends(get_db)):
    """
    POST-based verification endpoint for legacy integrations.
    """
    valid, res_dict, status_code = certificate_service.verify_certificate_by_id(db, payload.certificate_code)
    
    if not valid and status_code == 404:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content=res_dict,
        )

    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content=res_dict,
    )
