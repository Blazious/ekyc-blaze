from __future__ import annotations

import os
import sys
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path
from uuid import UUID

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy import inspect, select, text
from sqlalchemy.ext.asyncio import AsyncSession

# Load environment variables from .env file in this directory
load_dotenv(Path(__file__).resolve().parent / ".env")

# Ensure monorepo root imports work when running from services/otp/.
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.database.database import engine, get_session
from core.database.models import Base, OtpRecord, User
from otp_generator import (
    MAX_OTP_ATTEMPTS,
    calculate_expiry,
    generate_otp_code,
    hash_otp_code,
    verify_otp_code,
)
from schemas import SendOtpRequest, SendOtpResponse, VerifyOtpRequest, VerifyOtpResponse
from sms_sender import normalize_email, send_otp_email


OTP_SEND_WINDOW_MINUTES = 15
MAX_OTP_SENDS_PER_WINDOW = 3
OTP_RESEND_COOLDOWN_SECONDS = 60
LEGACY_PHONE_SENTINEL = "email_otp"


def ensure_otp_schema(connection) -> None:
    inspector = inspect(connection)
    if not inspector.has_table("otp_records"):
        return

    columns = {column["name"] for column in inspector.get_columns("otp_records")}
    if "email" not in columns:
        connection.execute(text("ALTER TABLE otp_records ADD COLUMN email VARCHAR(255)"))
        connection.execute(text("UPDATE otp_records SET email = phone_number WHERE email IS NULL"))

    connection.execute(text("CREATE INDEX IF NOT EXISTS ix_otp_records_email ON otp_records (email)"))
    connection.execute(text("CREATE INDEX IF NOT EXISTS ix_otp_records_created_at ON otp_records (created_at)"))


@asynccontextmanager
async def lifespan(_: FastAPI):
    async with engine.begin() as connection:
        await connection.run_sync(
            Base.metadata.create_all,
            tables=[User.__table__, OtpRecord.__table__],
        )
        await connection.run_sync(ensure_otp_schema)
    yield


app = FastAPI(title="OTP Verification Service", version="1.0.0", lifespan=lifespan)


async def get_db_session():
    async with get_session() as session:
        yield session


def parse_uuid(value: str, field_name: str) -> UUID:
    try:
        return UUID(value)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {field_name}.",
        ) from exc


def verify_error_response(message: str, attempts_remaining: int, status_code: int) -> JSONResponse:
    payload = VerifyOtpResponse(
        success=False,
        verified=False,
        message=message,
        attempts_remaining=max(0, attempts_remaining),
    )
    return JSONResponse(status_code=status_code, content=payload.model_dump(mode="json"))


def send_error_response(message: str, status_code: int) -> JSONResponse:
    payload = SendOtpResponse(success=False, message=message)
    return JSONResponse(status_code=status_code, content=payload.model_dump(mode="json"))


@app.post("/otp/send", response_model=SendOtpResponse, response_model_exclude_none=True)
async def send_otp(
    request: SendOtpRequest,
    session: AsyncSession = Depends(get_db_session),
) -> SendOtpResponse:
    user_uuid = parse_uuid(request.user_id, "user_id")

    user_result = await session.execute(select(User).where(User.id == user_uuid))
    user = user_result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    normalized_email = normalize_email(request.email)
    if normalize_email(user.email) != normalized_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The email address must match the signed-in user's email.",
        )

    now = datetime.utcnow()
    send_window_start = now - timedelta(minutes=OTP_SEND_WINDOW_MINUTES)

    recent_result = await session.execute(
        select(OtpRecord)
        .where(OtpRecord.email == normalized_email)
        .where(OtpRecord.created_at >= send_window_start)
        .order_by(OtpRecord.created_at.desc())
    )
    recent_records = list(recent_result.scalars().all())

    if len(recent_records) >= MAX_OTP_SENDS_PER_WINDOW:
        return send_error_response(
            "Too many OTP requests. Please wait 15 minutes before trying again.",
            status.HTTP_429_TOO_MANY_REQUESTS,
        )

    latest_record = recent_records[0] if recent_records else None
    if latest_record is not None:
        elapsed_seconds = (now - latest_record.created_at).total_seconds()
        if elapsed_seconds < OTP_RESEND_COOLDOWN_SECONDS:
            wait_seconds = int(OTP_RESEND_COOLDOWN_SECONDS - elapsed_seconds)
            return send_error_response(
                f"Please wait {wait_seconds} seconds before requesting another OTP.",
                status.HTTP_429_TOO_MANY_REQUESTS,
            )

    active_records_result = await session.execute(
        select(OtpRecord)
        .where(OtpRecord.email == normalized_email)
        .where(OtpRecord.verified.is_(False))
        .where(OtpRecord.expires_at > now)
    )
    for active_record in active_records_result.scalars().all():
        active_record.expires_at = now

    otp_code = generate_otp_code()
    expires_at = calculate_expiry()
    otp_record = OtpRecord(
        user_id=user_uuid,
        email=normalized_email,
        phone_number=LEGACY_PHONE_SENTINEL,
        code_hash=hash_otp_code(otp_code),
        expires_at=expires_at,
        verified=False,
        attempts=0,
    )

    session.add(otp_record)
    await session.flush()

    email_sent, email_message = await send_otp_email(normalized_email, otp_code)
    if not email_sent:
        await session.rollback()
        return send_error_response(email_message, status.HTTP_502_BAD_GATEWAY)

    await session.commit()

    return SendOtpResponse(
        success=True,
        message=email_message,
        otp_id=str(otp_record.id),
        expires_at=expires_at,
    )


@app.post("/otp/verify", response_model=VerifyOtpResponse)
async def verify_otp(
    request: VerifyOtpRequest,
    session: AsyncSession = Depends(get_db_session),
):
    otp_result = await session.execute(
        select(OtpRecord)
        .where(OtpRecord.email == normalize_email(request.email))
        .order_by(OtpRecord.created_at.desc())
    )
    otp_record = otp_result.scalars().first()
    if otp_record is None:
        return verify_error_response("OTP record not found for this email.", MAX_OTP_ATTEMPTS, status.HTTP_404_NOT_FOUND)

    if otp_record.verified:
        return verify_error_response("OTP has already been used.", 0, status.HTTP_400_BAD_REQUEST)

    if otp_record.expires_at <= datetime.utcnow():
        return verify_error_response("OTP has expired.", 0, status.HTTP_400_BAD_REQUEST)

    attempts_remaining = MAX_OTP_ATTEMPTS - otp_record.attempts
    if attempts_remaining <= 0:
        return verify_error_response(
            "OTP is no longer valid because the maximum verification attempts were used.",
            0,
            status.HTTP_400_BAD_REQUEST,
        )

    if verify_otp_code(request.otp, otp_record.code_hash):
        otp_record.verified = True
        await session.commit()
        return VerifyOtpResponse(
            success=True,
            verified=True,
            message="OTP verified successfully.",
            attempts_remaining=max(0, MAX_OTP_ATTEMPTS - otp_record.attempts),
        )

    otp_record.attempts += 1
    await session.commit()

    attempts_remaining = max(0, MAX_OTP_ATTEMPTS - otp_record.attempts)
    if attempts_remaining == 0:
        return VerifyOtpResponse(
            success=False,
            verified=False,
            message="Invalid OTP. Maximum verification attempts reached; this OTP is now invalid.",
            attempts_remaining=0,
        )

    return VerifyOtpResponse(
        success=False,
        verified=False,
        message="Invalid OTP code.",
        attempts_remaining=attempts_remaining,
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8004, reload=False)
