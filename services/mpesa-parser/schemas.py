from __future__ import annotations

from pydantic import BaseModel, Field


class MpesaParseResponse(BaseModel):
    success: bool
    error: str | None = None
    extracted_name: str | None = None
    extracted_phone: str | None = None
    name_match: bool = False
    phone_match: bool = False
    name_similarity: float | None = Field(default=None, ge=0.0, le=1.0)
    both_match: bool = False
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
