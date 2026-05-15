from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import Any

from jose import JWTError, jwt


ALGORITHM = "HS256"


def _secret_key() -> str:
    secret = os.getenv("SECRET_KEY")
    if not secret:
        raise RuntimeError("Missing environment variable SECRET_KEY for JWT signing.")
    return secret


def create_access_token(*, user_id: str, email: str, expires_delta: timedelta | None = None) -> str:
    """
    Create a JWT access token (HS256).
    """
    if expires_delta is None:
        expires_delta = timedelta(hours=24)

    now = datetime.now(timezone.utc)
    exp = now + expires_delta

    payload = {
        "sub": user_id,
        "email": email,
        "iat": int(now.timestamp()),
        "exp": exp,
        "type": "access",
    }
    return jwt.encode(payload, _secret_key(), algorithm=ALGORITHM)


def verify_access_token(token: str) -> dict[str, Any]:
    """
    Verify signature and expiry, return decoded JWT claims.
    """
    try:
        payload = jwt.decode(token, _secret_key(), algorithms=[ALGORITHM])
    except JWTError as e:
        raise ValueError(f"Invalid token: {e}") from e

    if payload.get("type") != "access":
        raise ValueError("Invalid token type.")

    if not payload.get("sub"):
        raise ValueError("Token missing subject (sub).")

    return payload

