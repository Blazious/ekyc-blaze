from __future__ import annotations

import re
from datetime import datetime

from pydantic import BaseModel, field_validator


EMAIL_REGEX = re.compile(r"^[^\s@]+@([^\s@.,]+\.)+[^\s@.,]{2,}$")


class SendOtpRequest(BaseModel):
    user_id: str
    email: str

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not EMAIL_REGEX.match(normalized):
            raise ValueError("Enter a valid email address.")
        return normalized


class SendOtpResponse(BaseModel):
    success: bool
    message: str
    otp_id: str | None = None
    expires_at: datetime | None = None


class VerifyOtpRequest(BaseModel):
    email: str
    otp: str

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not EMAIL_REGEX.match(normalized):
            raise ValueError("Enter a valid email address.")
        return normalized

    @field_validator("otp")
    @classmethod
    def validate_otp(cls, value: str) -> str:
        code = value.strip()
        if not re.fullmatch(r"\d{6}", code):
            raise ValueError("OTP must be a 6-digit code.")
        return code


class VerifyOtpResponse(BaseModel):
    success: bool
    verified: bool
    message: str
    attempts_remaining: int
