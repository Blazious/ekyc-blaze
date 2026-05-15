from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel


DocType = Literal["id_card", "passport", "driver_license"]


class StartKycRequest(BaseModel):
    doc_type: DocType


class StartKycResponse(BaseModel):
    kyc_job_id: str
    status: str


class SubmitDocumentResponse(BaseModel):
    kyc_job_id: str
    task_id: str
    status: str


class SubmitMpesaResponse(BaseModel):
    kyc_job_id: str
    status: str


class SendOtpRequest(BaseModel):
    kyc_job_id: str
    email: str | None = None


class SendOtpResponse(BaseModel):
    success: bool
    message: str
    otp_id: str | None = None
    expires_at: datetime | None = None


class VerifyOtpRequest(BaseModel):
    kyc_job_id: str
    email: str | None = None
    otp: str


class VerifyOtpResponse(BaseModel):
    verified: bool
    message: str


class SubmitDeviceRequest(BaseModel):
    kyc_job_id: str
    signals: dict[str, Any]


class SubmitDeviceResponse(BaseModel):
    fingerprint_hash: str
    is_trusted: bool


class FinaliseKycRequest(BaseModel):
    kyc_job_id: str


class FinaliseKycResponse(BaseModel):
    message: str


class KycSignalSummary(BaseModel):
    signal_type: str
    status: str
    score_awarded: int
    completed: bool
    details: str = ""
    result_data: dict[str, Any]


class KycStatusResponse(BaseModel):
    kyc_job_id: str
    status: str
    signals_completed: int
    signals_total: int
    email_sent: bool
    score: int | None = None
    score_band: str | None = None
    completed_at: datetime | None = None
    pdf_unlock_scheme: str | None = None
    ready_for_finalise: bool
    signals: list[KycSignalSummary]

class AdminReviewResponse(BaseModel):
    kyc_job_id: str
    applicant: str
    risk_band: str
    score: int | None
    status: str
    reason: str
    submitted_at: str
    notes: list[str]
    signals: list[KycSignalSummary]


class AdminDecisionRequest(BaseModel):
    kyc_job_id: str
    decision: Literal["approved", "rejected"]
    note: str | None = None


class KycJobSummary(BaseModel):
    kyc_job_id: str
    status: str
    score: int | None = None
    score_band: str | None = None
    signals_completed: int
    signals_total: int
    created_at: datetime
    completed_at: datetime | None = None


class KycResetResponse(BaseModel):
    message: str
    jobs_deleted: int
