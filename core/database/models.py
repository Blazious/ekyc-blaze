from __future__ import annotations

import enum
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Integer, String, Boolean, CheckConstraint, func, JSON, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy import Enum as SAEnum


class Base(DeclarativeBase):
    pass


class KycJobStatus(str, enum.Enum):
    pending = "pending"
    processing = "processing"
    completed = "completed"
    failed = "failed"
    review = "review"


class KycScoreBand(str, enum.Enum):
    unverified = "unverified"
    low = "low"
    partial = "partial"
    verified = "verified"


class KycSignalType(str, enum.Enum):
    ocr = "ocr"
    face_match = "face_match"
    mpesa = "mpesa"
    otp = "otp"
    device_fingerprint = "device_fingerprint"
    profile = "profile"


class KycSignalStatus(str, enum.Enum):
    passed = "passed"
    failed = "failed"
    skipped = "skipped"
    pending = "pending"


class User(Base):
    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    phone_number: Mapped[str | None] = mapped_column(String(32), nullable=True)
    full_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    is_admin: Mapped[bool] = mapped_column(Boolean(), server_default=func.false(), nullable=False, default=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    kyc_jobs: Mapped[list["KycJob"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    otp_records: Mapped[list["OtpRecord"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    device_fingerprints: Mapped[list["DeviceFingerprint"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )


class KycJob(Base):
    __tablename__ = "kyc_jobs"

    __table_args__ = (
        CheckConstraint(
            "score IS NULL OR (score >= 0 AND score <= 100)",
            name="ck_kyc_jobs_score_range",
        ),
    )

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    status: Mapped[KycJobStatus] = mapped_column(
        SAEnum(KycJobStatus, name="kyc_job_status"),
        nullable=False,
        default=KycJobStatus.pending,
    )
    score: Mapped[int | None] = mapped_column(Integer(), nullable=True)
    score_band: Mapped[KycScoreBand] = mapped_column(
        SAEnum(KycScoreBand, name="kyc_score_band"),
        nullable=False,
        default=KycScoreBand.unverified,
    )

    created_at: Mapped[datetime] = mapped_column(DateTime(), server_default=func.now(), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(), nullable=True)

    pdf_unlock_scheme: Mapped[str | None] = mapped_column(String(64), nullable=True)
    pdf_unlock_code: Mapped[str | None] = mapped_column(String(128), nullable=True)

    email_sent: Mapped[bool] = mapped_column(Boolean(), server_default=func.false(), nullable=False, default=False)

    user: Mapped["User"] = relationship(back_populates="kyc_jobs")
    signals: Mapped[list["KycSignal"]] = relationship(
        back_populates="kyc_job",
        cascade="all, delete-orphan",
    )
    device_fingerprints: Mapped[list["DeviceFingerprint"]] = relationship(
        back_populates="kyc_job",
        cascade="all, delete-orphan",
    )


class KycSignal(Base):
    __tablename__ = "kyc_signals"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    kyc_job_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("kyc_jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    signal_type: Mapped[KycSignalType] = mapped_column(
        SAEnum(KycSignalType, name="kyc_signal_type"),
        nullable=False,
    )
    status: Mapped[KycSignalStatus] = mapped_column(
        SAEnum(KycSignalStatus, name="kyc_signal_status"),
        nullable=False,
    )
    score_awarded: Mapped[int] = mapped_column(Integer(), nullable=False, default=0)
    result_data: Mapped[dict[str, Any]] = mapped_column(JSON(), nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(), server_default=func.now(), nullable=False)

    kyc_job: Mapped["KycJob"] = relationship(back_populates="signals")


class DeviceFingerprint(Base):
    __tablename__ = "device_fingerprints"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    kyc_job_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("kyc_jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    fingerprint_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    raw_signals: Mapped[dict[str, Any]] = mapped_column(JSON(), nullable=False, default=dict)
    is_trusted: Mapped[bool] = mapped_column(Boolean(), nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(), server_default=func.now(), nullable=False)

    user: Mapped["User"] = relationship(back_populates="device_fingerprints")
    kyc_job: Mapped["KycJob"] = relationship(back_populates="device_fingerprints")


class OtpRecord(Base):
    __tablename__ = "otp_records"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Retained for backward compatibility with older local databases.
    phone_number: Mapped[str] = mapped_column(String(32), nullable=False, default="email_otp")
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    code_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(), nullable=False)

    verified: Mapped[bool] = mapped_column(Boolean(), nullable=False, server_default=func.false(), default=False)
    attempts: Mapped[int] = mapped_column(Integer(), nullable=False, server_default="0", default=0)

    created_at: Mapped[datetime] = mapped_column(DateTime(), server_default=func.now(), nullable=False)

    user: Mapped["User"] = relationship(back_populates="otp_records")

