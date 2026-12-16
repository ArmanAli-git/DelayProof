from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field, field_validator


# ----------------------------------------------------
# System & Health Schemas

class HealthResponse(BaseModel):
    status: str = Field(default="ok", json_schema_extra={"example": "ok"})
    database: Optional[str] = Field(default=None, json_schema_extra={"example": "connected"})
    timestamp: Optional[datetime] = None


class ProjectStatusResponse(BaseModel):
    project: str
    status: str
    version: str
    docs: str


# ----------------------------------------------------
# Delay Checking Schemas (For POST /api/check-delay)
# ----------------------------------------------------

class DelayCheckRequest(BaseModel):
    transport_type: str = Field(..., description="Type of transport: train, bus, metro, flight", json_schema_extra={"example": "train"})
    transport_number: str = Field(..., description="Route or transport service number", json_schema_extra={"example": "12345"})
    source: str = Field(..., description="Starting station or stop", json_schema_extra={"example": "Central Station"})
    destination: str = Field(..., description="Destination station or stop", json_schema_extra={"example": "North Terminal"})
    journey_date: str = Field(..., description="Journey date in YYYY-MM-DD format", json_schema_extra={"example": "2026-08-18"})
    scheduled_arrival: str = Field(..., description="Scheduled arrival time (e.g. '10:00' or '10:00:00')", json_schema_extra={"example": "10:00"})
    actual_arrival: str = Field(..., description="Actual arrival time (e.g. '10:45' or '10:45:00')", json_schema_extra={"example": "10:45"})

    @field_validator("transport_type", "transport_number", "source", "destination")
    @classmethod
    def validate_non_empty_string(cls, v: str, info) -> str:
        if not isinstance(v, str) or not v.strip():
            raise ValueError(f"'{info.field_name}' must not be empty.")
        return v.strip()

    @field_validator("journey_date")
    @classmethod
    def validate_journey_date(cls, v: str) -> str:
        if not isinstance(v, str) or not v.strip():
            raise ValueError("journey_date must not be empty.")
        v_clean = v.strip()
        try:
            datetime.strptime(v_clean, "%Y-%m-%d")
            return v_clean
        except ValueError:
            try:
                parsed = datetime.fromisoformat(v_clean)
                return parsed.strftime("%Y-%m-%d")
            except ValueError:
                raise ValueError(f"Invalid journey_date '{v}'. Format must be YYYY-MM-DD.")

    @field_validator("scheduled_arrival", "actual_arrival")
    @classmethod
    def validate_time_field(cls, v: str, info) -> str:
        if not isinstance(v, str) or not v.strip():
            raise ValueError(f"'{info.field_name}' must not be empty.")
        v_clean = v.strip()
        valid = False

        # Try ISO datetimes 1st
        for dt_fmt in (
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d %H:%M",
            "%Y-%m-%d %I:%M:%S %p",
            "%Y-%m-%d %I:%M %p",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%dT%H:%M",
            "%Y-%m-%dT%H:%M:%S.%f",
        ):
            try:
                datetime.strptime(v_clean, dt_fmt)
                valid = True
                break
            except ValueError:
                pass

        if not valid:
            try:
                datetime.fromisoformat(v_clean)
                valid = True
            except ValueError:
                pass

        if not valid:
            # Normalized whitespace and uppercase (e.g., ' 2:30  pm ' -> '2:30 PM')
            v_norm = " ".join(v_clean.split()).upper()
            for fmt in (
                "%H:%M",
                "%H:%M:%S",
                "%I:%M %p",
                "%I:%M:%S %p",
                "%I:%M%p",
                "%I:%M:%S%p",
            ):
                try:
                    datetime.strptime(v_norm, fmt)
                    valid = True
                    break
                except ValueError:
                    pass

        if not valid:
            raise ValueError(
                f"Invalid time format for '{info.field_name}': '{v}'. Expected time (e.g., 'HH:MM', 'HH:MM:SS', or 'HH:MM AM/PM') or ISO datetime."
            )
        return v_clean


class DelayCheckResponse(BaseModel):
    delay_id: Optional[int] = Field(None, description="Database record ID of the created delay record")
    id: Optional[int] = Field(None, description="Database record ID of the created delay record (alias)")
    transport_number: str
    transport_type: Optional[str] = Field(default="train", description="Transport type")
    source: str
    destination: str
    journey_date: str
    scheduled_arrival: str
    actual_arrival: str
    delay_minutes: int
    status: str
    message: str

    model_config = {"from_attributes": True}


# ----------------------------------------------------
# Delay Record CRUD Schemas
# ----------------------------------------------------

class DelayCreate(BaseModel):
    transport_type: str = Field(..., json_schema_extra={"example": "train"})
    route_number: str = Field(..., json_schema_extra={"example": "TRAIN-12345"})
    source: str = Field(..., json_schema_extra={"example": "Central Station"})
    destination: str = Field(..., json_schema_extra={"example": "North Terminal"})
    scheduled_time: datetime
    actual_time: Optional[datetime] = None
    delay_minutes: int = Field(default=0, ge=0)
    status: str = Field(default="ON_TIME", json_schema_extra={"example": "DELAYED"})
    reason: Optional[str] = Field(None, json_schema_extra={"example": "Signal failure at Junction 4"})


class DelayResponse(BaseModel):
    id: int
    transport_type: str
    route_number: str
    source: str
    destination: str
    scheduled_time: datetime
    actual_time: Optional[datetime]
    delay_minutes: int
    status: str
    reason: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


# ----------------------------------------------------
# Certificate Schemas
# ----------------------------------------------------

class CertificateIssueRequest(BaseModel):
    """
    Request body for POST /api/certificates
    """
    delay_id: int = Field(..., description="ID of the verified delay record")
    passenger_name: Optional[str] = Field(None, description="Optional passenger name", json_schema_extra={"example": "Alice Johnson"})
    passenger_email: Optional[str] = Field(None, description="Optional passenger email", json_schema_extra={"example": "alice@example.com"})


# Maintain backward compatibility for legacy CertificateCreate
class CertificateCreate(BaseModel):
    passenger_name: str = Field(..., json_schema_extra={"example": "Alice Johnson"})
    passenger_email: Optional[str] = Field(None, json_schema_extra={"example": "alice@example.com"})
    transport_type: str = Field(..., json_schema_extra={"example": "train"})
    route_number: str = Field(..., json_schema_extra={"example": "TRAIN-12345"})
    source: Optional[str] = Field(None, json_schema_extra={"example": "Central Station"})
    destination: Optional[str] = Field(None, json_schema_extra={"example": "North Terminal"})
    delay_minutes: int = Field(..., ge=0, json_schema_extra={"example": 15})
    reason: Optional[str] = Field(None, json_schema_extra={"example": "Technical maintenance"})


class CertificateResponse(BaseModel):
    """
    Detailed certificate model representing the issued certificate.
    """
    certificate_id: str = Field(..., description="Unique certificate identifier, e.g. TDC-2026-000001")
    delay_id: Optional[int] = Field(None, description="Linked delay record ID")
    status: str = Field(default="verified", description="Certificate verification status")
    transport_type: Optional[str] = Field(default="train", description="Type of transport")
    transport_number: str = Field(..., description="Transport number / route number")
    source: str = Field(..., description="Origin location / station")
    destination: str = Field(..., description="Destination location / station")
    journey_date: Optional[str] = Field(None, description="Date of the journey")
    scheduled_arrival: Optional[str] = Field(None, description="Scheduled arrival time")
    actual_arrival: Optional[str] = Field(None, description="Actual arrival time")
    delay_minutes: int = Field(..., description="Confirmed delay in minutes")
    issued_at: datetime = Field(..., description="Certificate issue timestamp")
    pdf_url: str = Field(..., description="Relative download URL for PDF certificate")
    verification_url: Optional[str] = Field(None, description="Public verification endpoint URL")

    # Compatibility attributes
    id: Optional[int] = None
    certificate_code: Optional[str] = None
    passenger_name: Optional[str] = None
    passenger_email: Optional[str] = None
    route_number: Optional[str] = None
    reason: Optional[str] = None
    issue_date: Optional[datetime] = None
    is_valid: Optional[bool] = None

    model_config = {"from_attributes": True}


class CertificateInfoResponse(BaseModel):
    """
    Schema for GET /api/certificates/{certificate_id}
    """
    certificate_id: str
    status: str
    transport_number: str
    source: str
    destination: str
    delay_minutes: int
    issued_at: datetime
    pdf_url: str

    model_config = {"from_attributes": True}


class CertificateListItemResponse(BaseModel):
    """Safe frontend-facing item returned by GET /api/certificates."""
    certificate_id: str
    passenger_name: Optional[str] = None
    transport_number: str
    source: str
    destination: str
    journey_date: Optional[str] = None
    delay_minutes: int
    status: str
    issued_at: datetime
    pdf_url: str

    model_config = {"from_attributes": True}


# ----------------------------------------------------
# Verification Schemas
# ----------------------------------------------------

class VerificationRequest(BaseModel):
    certificate_code: str = Field(..., json_schema_extra={"example": "TDC-2026-000001"})


class VerificationResponse(BaseModel):
    """
    Schema for GET /api/verify/{certificate_id} and POST /api/verify
    """
    valid: bool
    certificate_id: Optional[str] = None
    status: Optional[str] = None
    transport_number: Optional[str] = None
    source: Optional[str] = None
    destination: Optional[str] = None
    delay_minutes: Optional[int] = None
    message: str

    # Legacy fields
    certificate_code: Optional[str] = None
    is_valid: Optional[bool] = None
    certificate: Optional[CertificateResponse] = None

    model_config = {"from_attributes": True}
