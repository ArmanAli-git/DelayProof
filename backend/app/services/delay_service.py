import logging
import json
import math
from datetime import datetime, date, timedelta
from typing import List, Optional, Tuple
from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from app.models import DelayRecord
from app.schemas import DelayCreate, DelayCheckRequest, DelayCheckResponse
from app.services.railradar_client import RailRadarError, get_journey_timing

logger = logging.getLogger(__name__)


def _minutes_late(diff_seconds: float) -> int:
    """Whole minutes late, rounded to nearest so figures match RailRadar's delayArrival."""
    return max(0, math.floor(diff_seconds / 60 + 0.5))


def _parse_journey_date(date_str: str) -> date:
    """Parse journey date string into a date object."""
    date_str = date_str.strip()
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        try:
            return datetime.fromisoformat(date_str).date()
        except ValueError:
            raise ValueError(f"Invalid journey_date '{date_str}'. Expected format is YYYY-MM-DD.")


def _parse_time_value(time_str: str, journey_date: date) -> datetime:
    time_str = time_str.strip()
    for dt_fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M",
        "%Y-%m-%dT%H:%M:%S.%f",
    ):
        try:
            return datetime.strptime(time_str, dt_fmt)
        except ValueError:
            pass

    normalized = " ".join(time_str.split()).upper()
    for t_fmt in ("%H:%M:%S", "%H:%M", "%I:%M %p", "%I:%M%p"):
        try:
            return datetime.combine(journey_date, datetime.strptime(normalized, t_fmt).time())
        except ValueError:
            pass

    raise ValueError(f"Invalid time format '{time_str}'. Expected HH:MM, HH:MM:SS, or HH:MM AM/PM.")


def calculate_delay(
    journey_date_str: str,
    scheduled_arrival_str: str,
    actual_arrival_str: str,
) -> Tuple[int, str, datetime, datetime]:
    j_date = _parse_journey_date(journey_date_str)
    scheduled_dt = _parse_time_value(scheduled_arrival_str, j_date)
    actual_dt = _parse_time_value(actual_arrival_str, j_date)
    if actual_dt < scheduled_dt:
        if (scheduled_dt - actual_dt).total_seconds() > 12 * 3600:
            # Midnight crossing: actual arrived tomorrow by up to 12 hours
            actual_dt += timedelta(days=1)
        else:
            raise ValueError(
                f"Actual arrival {actual_arrival_str} cannot be earlier than scheduled "
                f"{scheduled_arrival_str} without crossing midnight."
            )
    diff_seconds = (actual_dt - scheduled_dt).total_seconds()
    diff_minutes = _minutes_late(diff_seconds)
    status_val = "verified" if diff_minutes > 0 else "on_time"
    return diff_minutes, status_val, scheduled_dt, actual_dt


def recalculate_record_delay(delay_record: DelayRecord) -> int:
    """Recompute a stored delay record when its timings change.

    Handles overnight offsets correctly: if the actual arrival was recorded as
    later than the scheduled time but more than 12 hours late, add a day.
    Records where timings are missing are left unchanged.
    """
    if not delay_record.scheduled_time or not delay_record.actual_time:
        return delay_record.delay_minutes or 0
    scheduled_dt = delay_record.scheduled_time
    actual_dt = delay_record.actual_time
    if actual_dt < scheduled_dt:
        if (scheduled_dt - actual_dt).total_seconds() > 12 * 3600:
            actual_dt += timedelta(days=1)
    diff_seconds = (actual_dt - scheduled_dt).total_seconds()
    return _minutes_late(diff_seconds)


def check_delay_status(db: Session, request: DelayCheckRequest) -> DelayCheckResponse:
    """Verify transport delay status using authoritative RailRadar live data."""
    try:
        railradar_data = get_journey_timing(
            train_number=request.transport_number,
            journey_date=request.journey_date,
            source_station_code=request.source,
            destination_station_code=request.destination,
        )
    except RailRadarError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc


    scheduled_aware = datetime.fromisoformat(railradar_data["scheduled_arrival"].replace("Z", "+00:00"))
    actual_aware = datetime.fromisoformat(railradar_data["actual_arrival"].replace("Z", "+00:00"))

    diff_seconds = (actual_aware - scheduled_aware).total_seconds()
    delay_minutes = _minutes_late(diff_seconds)
    status_val = "verified" if delay_minutes >= 10 else "on_time"

    audit_metadata = railradar_data.get("audit", {})
    audit_metadata["verified_delay"] = delay_minutes
    audit_metadata["status"] = status_val

    scheduled_dt = scheduled_aware.replace(tzinfo=None)
    actual_dt = actual_aware.replace(tzinfo=None)

    db_record = DelayRecord(
        transport_type=request.transport_type,
        route_number=request.transport_number,
        source=request.source,
        destination=request.destination,
        scheduled_time=scheduled_dt,
        actual_time=actual_dt,
        delay_minutes=delay_minutes,
        status=status_val,
        reason=json.dumps(audit_metadata),
    )
    db.add(db_record)
    db.commit()
    db.refresh(db_record)

    message = f"{request.transport_type.capitalize()} {request.transport_number} verified with {delay_minutes} minutes delay."

    return DelayCheckResponse(
        delay_id=db_record.id,
        id=db_record.id,
        transport_number=request.transport_number,
        transport_type=request.transport_type,
        source=request.source,
        destination=request.destination,
        journey_date=request.journey_date,
        scheduled_arrival=scheduled_dt.strftime("%H:%M"),
        actual_arrival=actual_dt.strftime("%H:%M"),
        delay_minutes=delay_minutes,
        status=status_val,
        message=message,
    )


def get_all_delays(db: Session, skip: int = 0, limit: int = 50) -> List[DelayRecord]:
    return db.query(DelayRecord).order_by(DelayRecord.created_at.desc()).offset(skip).limit(limit).all()


def get_delay_by_id(db: Session, delay_id: int) -> Optional[DelayRecord]:
    return db.query(DelayRecord).filter(DelayRecord.id == delay_id).first()


def create_delay_record(db: Session, delay_data: DelayCreate) -> DelayRecord:
    db_record = DelayRecord(
        transport_type=delay_data.transport_type,
        route_number=delay_data.route_number,
        source=delay_data.source,
        destination=delay_data.destination,
        scheduled_time=delay_data.scheduled_time,
        actual_time=delay_data.actual_time,
        delay_minutes=delay_data.delay_minutes,
        status=delay_data.status,
        reason=delay_data.reason,
    )
    db.add(db_record)
    db.commit()
    db.refresh(db_record)
    logger.info(f"Created delay record ID {db_record.id} for route {db_record.route_number}")
    return db_record
