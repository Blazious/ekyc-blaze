from datetime import datetime

from pydantic import BaseModel, Field


class SignalReportEntry(BaseModel):
    status: str
    score_awarded: int = Field(ge=0)
    details: str


class OCRExtractedData(BaseModel):
    full_name: str = ""
    id_number: str = ""
    date_of_birth: str = ""
    issuing_district: str = ""


class KYCReportSignals(BaseModel):
    ocr: SignalReportEntry
    face_match: SignalReportEntry
    mpesa: SignalReportEntry
    otp: SignalReportEntry
    device: SignalReportEntry
    profile: SignalReportEntry


class KYCReportData(BaseModel):
    kyc_reference: str
    user_full_name: str
    user_email: str
    completed_at: datetime
    total_score: int = Field(ge=0, le=100)
    score_band: str
    pdf_unlock_code: str
    pdf_unlock_scheme: str
    signals: KYCReportSignals
    ocr_extracted: OCRExtractedData
