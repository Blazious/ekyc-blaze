from __future__ import annotations

import bcrypt
import os
import secrets
from datetime import datetime, timedelta


OTP_LENGTH = 6
DEFAULT_EXPIRY_MINUTES = 10
MAX_OTP_ATTEMPTS = 5
BCRYPT_ROUNDS = 10


def generate_otp_code() -> str:
    return str(secrets.randbelow(900000) + 100000)


def hash_otp_code(code: str) -> str:
    return bcrypt.hashpw(
        code.encode("utf-8"),
        bcrypt.gensalt(rounds=BCRYPT_ROUNDS),
    ).decode("utf-8")


def verify_otp_code(code: str, code_hash: str) -> bool:
    try:
        return bcrypt.checkpw(code.encode("utf-8"), code_hash.encode("utf-8"))
    except ValueError:
        return False


def get_expiry_minutes() -> int:
    raw_value = os.getenv("OTP_EXPIRY_MINUTES", str(DEFAULT_EXPIRY_MINUTES))
    try:
        minutes = int(raw_value)
    except ValueError:
        return DEFAULT_EXPIRY_MINUTES

    return minutes if minutes > 0 else DEFAULT_EXPIRY_MINUTES


def calculate_expiry(now: datetime | None = None) -> datetime:
    current_time = now or datetime.utcnow()
    return current_time + timedelta(minutes=get_expiry_minutes())
