from __future__ import annotations

import sys
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

# Ensure monorepo root imports work when running from services/device-fingerprint/.
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.database.database import engine, get_session
from core.database.models import Base, DeviceFingerprint, KycJob, User
from evaluator import evaluate_signals
from schemas import DeviceCheckResponse, DeviceFingerprintRequest, DeviceFingerprintResponse, DeviceSignals


SERVICE_DIR = Path(__file__).resolve().parent
STATIC_DIR = SERVICE_DIR / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    async with engine.begin() as connection:
        await connection.run_sync(
            Base.metadata.create_all,
            tables=[User.__table__, KycJob.__table__, DeviceFingerprint.__table__],
        )
    yield


app = FastAPI(title="Device Fingerprinting Service", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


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


async def has_shared_device(
    session: AsyncSession,
    fingerprint_hash: str,
    user_id: UUID,
) -> bool:
    result = await session.execute(
        select(DeviceFingerprint)
        .where(DeviceFingerprint.fingerprint_hash == fingerprint_hash)
        .where(DeviceFingerprint.user_id != user_id)
        .limit(1)
    )
    return result.scalar_one_or_none() is not None


async def evaluate_with_duplicate_check(
    session: AsyncSession,
    signals: DeviceSignals,
    user_id: UUID,
):
    preliminary = evaluate_signals(signals, shared_device=False)
    shared_device = await has_shared_device(session, preliminary.fingerprint_hash, user_id)
    return evaluate_signals(signals, shared_device=shared_device)


@app.post("/device/fingerprint", response_model=DeviceFingerprintResponse)
async def create_fingerprint(
    request: DeviceFingerprintRequest,
    session: AsyncSession = Depends(get_db_session),
) -> DeviceFingerprintResponse:
    user_uuid = parse_uuid(request.user_id, "user_id")
    kyc_job_uuid = parse_uuid(request.kyc_job_id, "kyc_job_id")

    user_result = await session.execute(select(User).where(User.id == user_uuid))
    user = user_result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    kyc_job_result = await session.execute(select(KycJob).where(KycJob.id == kyc_job_uuid))
    kyc_job = kyc_job_result.scalar_one_or_none()
    if kyc_job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="KYC job not found.")
    if kyc_job.user_id != user_uuid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="KYC job does not belong to the provided user.",
        )

    evaluation = await evaluate_with_duplicate_check(session, request.signals, user_uuid)

    fingerprint_record = DeviceFingerprint(
        user_id=user_uuid,
        kyc_job_id=kyc_job_uuid,
        fingerprint_hash=evaluation.fingerprint_hash,
        raw_signals=request.signals.model_dump(mode="json"),
        is_trusted=evaluation.is_trusted,
    )
    session.add(fingerprint_record)
    await session.commit()

    return DeviceFingerprintResponse(
        fingerprint_hash=evaluation.fingerprint_hash,
        is_trusted=evaluation.is_trusted,
        risk_flags=evaluation.risk_flags,
        confidence=evaluation.confidence,
        device_type=evaluation.device_type,
    )


@app.get("/device/check/{user_id}", response_model=DeviceCheckResponse)
async def check_user_fingerprints(
    user_id: str,
    session: AsyncSession = Depends(get_db_session),
) -> DeviceCheckResponse:
    user_uuid = parse_uuid(user_id, "user_id")

    records_result = await session.execute(
        select(DeviceFingerprint)
        .where(DeviceFingerprint.user_id == user_uuid)
        .order_by(DeviceFingerprint.created_at.desc())
    )
    records = list(records_result.scalars().all())

    if not records:
        return DeviceCheckResponse(
            has_fingerprint=False,
            is_trusted=False,
            fingerprint_count=0,
            risk_flags=[],
        )

    latest_record = records[0]
    risk_flags: list[str] = []
    latest_is_trusted = latest_record.is_trusted

    try:
        latest_signals = DeviceSignals.model_validate(latest_record.raw_signals)
        evaluation = await evaluate_with_duplicate_check(session, latest_signals, user_uuid)
        risk_flags = evaluation.risk_flags
        latest_is_trusted = evaluation.is_trusted
    except Exception:
        risk_flags = ["invalid_stored_signals"]
        latest_is_trusted = False

    return DeviceCheckResponse(
        has_fingerprint=True,
        is_trusted=latest_is_trusted,
        fingerprint_count=len(records),
        risk_flags=risk_flags,
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8005, reload=False)
