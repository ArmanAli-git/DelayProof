import logging
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas import DelayCreate, DelayResponse, DelayCheckRequest, DelayCheckResponse
from app.services import delay_service

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Delays"])


@router.post(
    "/check-delay",
    response_model=DelayCheckResponse,
    status_code=status.HTTP_200_OK,
    summary="Check delay status for a transport route",
    description="Check whether a specific transport route (train, bus, metro, etc.) is delayed or on time.",
)
def check_delay(request: DelayCheckRequest, db: Session = Depends(get_db)):
    """
    Endpoint for checking transport delay.
    Calculates delay difference in minutes, determines verified/on_time status,
    persists record into PostgreSQL, and returns verified status details.
    """
    try:
        return delay_service.check_delay_status(db, request)
    except HTTPException:
        raise
    except ValueError as e:
        logger.warning(f"Invalid input for delay check on {request.transport_number}: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except Exception as e:
        logger.error(f"Error checking delay for {request.transport_number}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while checking transport delay: {str(e)}",
        )


@router.get(
    "/delays",
    response_model=List[DelayResponse],
    status_code=status.HTTP_200_OK,
    summary="Get all delay records",
    description="Retrieve a list of recorded transport delays with pagination.",
)
def get_delays(skip: int = 0, limit: int = 50, db: Session = Depends(get_db)):
    try:
        return delay_service.get_all_delays(db, skip=skip, limit=limit)
    except Exception as e:
        logger.error(f"Error fetching delay records: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve delay records.",
        )


@router.get(
    "/delays/{delay_id}",
    response_model=DelayResponse,
    status_code=status.HTTP_200_OK,
    summary="Get a specific delay record",
)
def get_delay(delay_id: int, db: Session = Depends(get_db)):
    delay = delay_service.get_delay_by_id(db, delay_id=delay_id)
    if not delay:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Delay record with ID {delay_id} not found.",
        )
    return delay


@router.post(
    "/delays",
    response_model=DelayResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new delay record",
    description="Record a new transport delay incident in the database.",
)
def create_delay(delay_data: DelayCreate, db: Session = Depends(get_db)):
    try:
        return delay_service.create_delay_record(db, delay_data)
    except Exception as e:
        logger.error(f"Error creating delay record: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create delay record.",
        )
