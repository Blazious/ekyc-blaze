from __future__ import annotations

from pydantic import BaseModel


class KYCEmailPayload(BaseModel):
    to_email: str
    to_name: str
    kyc_reference: str
    score_band: str
    pdf_bytes: bytes
    pdf_unlock_scheme: str
    pdf_filename: str
