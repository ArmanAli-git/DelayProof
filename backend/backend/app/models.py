from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, Boolean, Text, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base


class DelayRecord(Base):
    """
    Model representing a transport delay incident or schedule record.
    """
    __tablename__ = "delay_records"

    id = Column(Integer, primary_key=True, index=True)
    transport_type = Column(String(50), nullable=False, index=True)  # e.g., 'train', 'bus', 'metro', 'flight'
    route_number = Column(String(100), nullable=False, index=True)   # e.g., 'TRAIN-12345', 'BUS-42'
    source = Column(String(150), nullable=False)
    destination = Column(String(150), nullable=False)
    scheduled_time = Column(DateTime, nullable=False)
    actual_time = Column(DateTime, nullable=True)
    delay_minutes = Column(Integer, default=0, nullable=False)
    status = Column(String(50), default="ON_TIME", nullable=False)   # 'ON_TIME', 'verified', 'DELAYED', 'CANCELLED'
    reason = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    @property
    def transport_number(self):
        return self.route_number

    @transport_number.setter
    def transport_number(self, value):
        self.route_number = value

    def __repr__(self):
        return f"<DelayRecord(id={self.id}, route={self.route_number}, delay={self.delay_minutes}m, status={self.status})>"


class DelayCertificate(Base):
    """
    Model representing an official verified transport delay certificate.
    """
    __tablename__ = "delay_certificates"

    id = Column(Integer, primary_key=True, index=True)
    certificate_id = Column(String(100), unique=True, index=True, nullable=False)  # e.g., 'TDC-2026-000001'
    delay_id = Column(Integer, ForeignKey("delay_records.id", ondelete="SET NULL"), nullable=True, index=True)
    passenger_name = Column(String(150), nullable=True, default="Valued Passenger")
    passenger_email = Column(String(150), nullable=True)
    transport_type = Column(String(50), nullable=False, default="train")
    route_number = Column(String(100), nullable=False)  # Transport number / route number
    source = Column(String(150), nullable=False)
    destination = Column(String(150), nullable=False)
    scheduled_time = Column(DateTime, nullable=True)
    actual_time = Column(DateTime, nullable=True)
    journey_date = Column(String(50), nullable=True)
    delay_minutes = Column(Integer, nullable=False, default=0)
    status = Column(String(50), default="verified", nullable=False)
    reason = Column(Text, nullable=True)
    verification_code = Column(String(255), nullable=False)  # Secure verification token / hash
    pdf_path = Column(String(500), nullable=True)            # Local filesystem path to generated PDF
    issued_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    is_valid = Column(Boolean, default=True, nullable=False)

    # Relationship too DelayRecord
    delay_record = relationship("DelayRecord", backref="certificates")

    @property
    def transport_number(self):
        return self.route_number

    @transport_number.setter
    def transport_number(self, value):
        self.route_number = value

    @property
    def certificate_code(self):
        return self.certificate_id

    @certificate_code.setter
    def certificate_code(self, value):
        self.certificate_id = value

    @property
    def issue_date(self):
        return self.issued_at

    @issue_date.setter
    def issue_date(self, value):
        self.issued_at = value

    def __repr__(self):
        return f"<DelayCertificate(certificate_id={self.certificate_id}, delay_id={self.delay_id}, status={self.status})>"

