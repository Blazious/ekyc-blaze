from __future__ import annotations

import asyncio
import base64
import logging
import os
import socket
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from urllib.parse import urlparse
from uuid import UUID
from uuid import uuid4

import httpx
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

# Configure logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

load_dotenv(Path(__file__).resolve().parent / ".env")

from core.auth.dependencies import get_current_user
from core.database.database import engine, get_session
from core.database.models import Base, DeviceFingerprint, KycJob, KycJobStatus, KycSignal, KycSignalStatus, KycSignalType, User
from orchestrator.celery_app import celery_app
from orchestrator.schemas import (
    AdminDecisionRequest,
    AdminReviewResponse,
    FinaliseKycRequest,
    FinaliseKycResponse,
    KycJobSummary,
    KycResetResponse,
    KycSignalSummary,
    KycStatusResponse,
    SendOtpRequest,
    SendOtpResponse,
    StartKycRequest,
    StartKycResponse,
    SubmitDeviceRequest,
    SubmitDeviceResponse,
    SubmitDocumentResponse,
    SubmitMpesaResponse,
    VerifyOtpRequest,
    VerifyOtpResponse,
)


OTP_SERVICE_URL = os.getenv("OTP_SERVICE_URL", "http://localhost:8004")
DEVICE_SERVICE_URL = os.getenv("DEVICE_SERVICE_URL", "http://localhost:8005")
SIGNALS_TOTAL = 6
SIGNAL_ORDER = (
    KycSignalType.ocr,
    KycSignalType.face_match,
    KycSignalType.mpesa,
    KycSignalType.otp,
    KycSignalType.device_fingerprint,
    KycSignalType.profile,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    async with engine.begin() as connection:
        await connection.run_sync(
            Base.metadata.create_all,
            tables=[User.__table__, KycJob.__table__, KycSignal.__table__],
        )
    yield


app = FastAPI(title="KYC Orchestrator", version="1.0.0", lifespan=lifespan)


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return {"detail": f"Internal server error: {str(exc)}"}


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


async def get_job_for_user(session: AsyncSession, kyc_job_id: str, user_id: UUID) -> KycJob:
    job_uuid = parse_uuid(kyc_job_id, "kyc_job_id")
    result = await session.execute(
        select(KycJob).where(KycJob.id == job_uuid).where(KycJob.user_id == user_id)
    )
    job = result.scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="KYC job not found.")
    return job


async def get_signal(session: AsyncSession, kyc_job_id: UUID, signal_type: KycSignalType) -> KycSignal | None:
    result = await session.execute(
        select(KycSignal)
        .where(KycSignal.kyc_job_id == kyc_job_id)
        .where(KycSignal.signal_type == signal_type)
    )
    return result.scalar_one_or_none()


async def upsert_signal(
    session: AsyncSession,
    *,
    kyc_job_id: UUID,
    signal_type: KycSignalType,
    status_value: KycSignalStatus,
    result_data: dict[str, Any],
) -> KycSignal:
    signal = await get_signal(session, kyc_job_id, signal_type)
    if signal is None:
        signal = KycSignal(
            kyc_job_id=kyc_job_id,
            signal_type=signal_type,
            status=status_value,
            score_awarded=0,
            result_data=result_data,
        )
        session.add(signal)
        return signal

    signal.status = status_value
    signal.result_data = result_data
    return signal


def build_signal_summary(signal: KycSignal) -> KycSignalSummary:
    result_data = signal.result_data or {}
    return KycSignalSummary(
        signal_type=signal.signal_type.value,
        status=signal.status.value,
        score_awarded=int(signal.score_awarded or 0),
        completed=bool(result_data.get("completed", False)),
        details=str(result_data.get("details", "") or ""),
        result_data=result_data,
    )


def are_signals_ready_for_finalise(signals: list[KycSignal]) -> bool:
    required_signal_types = {
        KycSignalType.ocr,
        KycSignalType.face_match,
        KycSignalType.mpesa,
        KycSignalType.otp,
        KycSignalType.device_fingerprint,
    }
    completed_types = {
        signal.signal_type
        for signal in signals
        if signal.signal_type in required_signal_types and signal.status != KycSignalStatus.pending
    }
    return completed_types == required_signal_types


async def seed_signal_rows(session: AsyncSession, job: KycJob, user: User, doc_type: str) -> None:
    has_name = bool(user.full_name)
    has_phone = bool(user.phone_number)
    has_email = bool(user.email)
    profile_status = KycSignalStatus.passed if has_name else KycSignalStatus.failed

    pending_signals = {
        KycSignalType.ocr: {"completed": False, "doc_type": doc_type},
        KycSignalType.face_match: {"completed": False},
        KycSignalType.mpesa: {"completed": False},
        KycSignalType.otp: {"completed": False},
        KycSignalType.device_fingerprint: {"completed": False},
    }

    for signal_type, result_data in pending_signals.items():
        session.add(
            KycSignal(
                kyc_job_id=job.id,
                signal_type=signal_type,
                status=KycSignalStatus.pending,
                score_awarded=0,
                result_data=result_data,
            )
        )

    session.add(
        KycSignal(
            kyc_job_id=job.id,
            signal_type=KycSignalType.profile,
            status=profile_status,
            score_awarded=0,
            result_data={
                "completed": True,
                "has_name": has_name,
                "has_phone": has_phone,
                "has_email": has_email,
                "details": (
                    f"Profile completeness - name={has_name}, phone={has_phone}, email={has_email}."
                ),
            },
        )
    )


def encode_bytes(raw_bytes: bytes) -> str:
    return base64.b64encode(raw_bytes).decode("utf-8")


async def call_json_service(method: str, url: str, **kwargs) -> tuple[int, dict[str, Any]]:
    async with httpx.AsyncClient(timeout=60.0) as client:
        try:
            response = await client.request(method, url, **kwargs)
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Upstream service request failed: {exc}",
            ) from exc

    try:
        payload = response.json()
    except ValueError:
        payload = {"message": response.text or "Invalid JSON response from upstream service."}

    return response.status_code, payload


async def queue_task(
    session: AsyncSession,
    job: KycJob,
    *,
    task_name: str,
    args: list[str],
):
    previous_status = job.status
    job.status = KycJobStatus.processing
    await session.commit()

    if not celery_broker_available():
        logger.warning(
            "Celery broker is unavailable. Running task '%s' in-process instead.",
            task_name,
        )
        return dispatch_local_task(task_name=task_name, args=args)

    try:
        return celery_app.send_task(task_name, args=args)
    except Exception as exc:
        logger.warning(
            "Celery dispatch failed for task '%s'. Falling back to in-process execution. Error: %s",
            task_name,
            exc,
            exc_info=True,
        )
        try:
            return dispatch_local_task(task_name=task_name, args=args)
        except Exception as local_exc:
            job.status = previous_status
            await session.commit()
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Failed to queue background task '{task_name}': {local_exc}",
            ) from local_exc


def dispatch_local_task(*, task_name: str, args: list[str]) -> SimpleNamespace:
    from orchestrator import tasks as orchestrator_tasks

    task_map = {
        "orchestrator.run_ocr_and_face_match": orchestrator_tasks.run_ocr_and_face_match,
        "orchestrator.run_mpesa_check": orchestrator_tasks.run_mpesa_check,
        "orchestrator.finalise_kyc": orchestrator_tasks.finalise_kyc,
    }

    task_fn = task_map.get(task_name)
    if task_fn is None:
        raise RuntimeError(f"No local fallback registered for task '{task_name}'.")

    task_id = str(uuid4())

    async def run_in_background() -> None:
        try:
            await asyncio.to_thread(task_fn, *args)
        except Exception:
            logger.exception("Local background task '%s' failed.", task_name)

    asyncio.create_task(run_in_background())
    return SimpleNamespace(id=task_id)


def celery_broker_available() -> bool:
    broker_url = str(celery_app.conf.broker_url or "")
    parsed = urlparse(broker_url)

    if parsed.scheme != "redis" or not parsed.hostname or parsed.port is None:
        return True

    try:
        with socket.create_connection((parsed.hostname, parsed.port), timeout=0.25):
            return True
    except OSError:
        return False


@app.post("/kyc/start", response_model=StartKycResponse)
async def start_kyc(
    request: StartKycRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> StartKycResponse:
    logger.info(f"Starting KYC for user {current_user.id} with doc_type {request.doc_type}")
    try:
        job = KycJob(user_id=current_user.id, status=KycJobStatus.pending)
        session.add(job)
        await session.flush()
        logger.info(f"Created KYC job {job.id}")
        
        await seed_signal_rows(session, job, current_user, request.doc_type)
        logger.info(f"Seeded signal rows for job {job.id}")
        
        await session.commit()
        logger.info(f"Committed KYC job {job.id}")
        
        return StartKycResponse(kyc_job_id=str(job.id), status=job.status.value)
    except Exception as exc:
        logger.error(f"Error starting KYC: {exc}", exc_info=True)
        raise

    return StartKycResponse(kyc_job_id=str(job.id), status=job.status.value)


@app.post("/kyc/submit-document", response_model=SubmitDocumentResponse)
async def submit_document(
    kyc_job_id: str = Form(...),
    document: UploadFile = File(...),
    selfie: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> SubmitDocumentResponse:
    job = await get_job_for_user(session, kyc_job_id, current_user.id)
    ocr_signal = await get_signal(session, job.id, KycSignalType.ocr)
    if ocr_signal is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="OCR signal was not initialised.")

    doc_type = (ocr_signal.result_data or {}).get("doc_type")
    if not doc_type:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Document type is missing for this KYC job.")

    document_bytes = await document.read()
    selfie_bytes = await selfie.read()
    if not document_bytes or not selfie_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Document and selfie files are required.")

    task = await queue_task(
        session,
        job,
        task_name="orchestrator.run_ocr_and_face_match",
        args=[
            str(job.id),
            encode_bytes(document_bytes),
            encode_bytes(selfie_bytes),
            doc_type,
            document.filename or "document.jpg",
            document.content_type or "application/octet-stream",
        ],
    )

    return SubmitDocumentResponse(kyc_job_id=str(job.id), task_id=task.id, status=job.status.value)


@app.post("/kyc/submit-mpesa", response_model=SubmitMpesaResponse)
async def submit_mpesa(
    kyc_job_id: str = Form(...),
    statement: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> SubmitMpesaResponse:
    job = await get_job_for_user(session, kyc_job_id, current_user.id)
    statement_bytes = await statement.read()
    if not statement_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Statement PDF is required.")

    await queue_task(
        session,
        job,
        task_name="orchestrator.run_mpesa_check",
        args=[str(job.id), encode_bytes(statement_bytes)],
    )

    return SubmitMpesaResponse(kyc_job_id=str(job.id), status=job.status.value)


@app.post("/kyc/send-otp", response_model=SendOtpResponse)
async def send_otp(
    request: SendOtpRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> SendOtpResponse:
    job = await get_job_for_user(session, request.kyc_job_id, current_user.id)
    current_user_email = (current_user.email or "").strip().lower()
    email = (request.email or current_user.email or "").strip().lower()
    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An email address is required before sending an OTP.",
        )
    if current_user_email and email != current_user_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OTP can only be sent to the signed-in user's email address.",
        )

    status_code, payload = await call_json_service(
        "POST",
        f"{OTP_SERVICE_URL}/otp/send",
        json={"user_id": str(current_user.id), "email": email},
    )

    send_success = bool(payload.get("success", False)) and status_code < 400
    message = str(payload.get("message") or payload.get("detail") or "Failed to send OTP.")

    await upsert_signal(
        session,
        kyc_job_id=job.id,
        signal_type=KycSignalType.otp,
        status_value=KycSignalStatus.pending,
        result_data={
            "completed": False,
            "otp_sent": send_success,
            "email": email,
            "otp_id": str(payload.get("otp_id", "") or ""),
            "expires_at": payload.get("expires_at"),
            "details": message,
            "raw_response": payload,
        },
    )
    await session.commit()

    if status_code in {status.HTTP_400_BAD_REQUEST, status.HTTP_404_NOT_FOUND, status.HTTP_409_CONFLICT, status.HTTP_422_UNPROCESSABLE_ENTITY, status.HTTP_429_TOO_MANY_REQUESTS}:
        raise HTTPException(status_code=status_code, detail=message)

    if not send_success:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=message,
        )

    return SendOtpResponse(
        success=True,
        message=message,
        otp_id=str(payload.get("otp_id", "") or "") or None,
        expires_at=payload.get("expires_at"),
    )


@app.post("/kyc/verify-otp", response_model=VerifyOtpResponse)
async def verify_otp(
    request: VerifyOtpRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> VerifyOtpResponse:
    job = await get_job_for_user(session, request.kyc_job_id, current_user.id)
    current_user_email = (current_user.email or "").strip().lower()
    email = (request.email or current_user.email or "").strip().lower()
    if current_user_email and email != current_user_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OTP can only be verified against the signed-in user's email address.",
        )
    status_code, payload = await call_json_service(
        "POST",
        f"{OTP_SERVICE_URL}/otp/verify",
        json={"email": email, "otp": request.otp},
    )

    verified = bool(payload.get("verified", False))
    message = str(payload.get("message") or payload.get("detail") or "OTP verification failed.")
    signal_status = KycSignalStatus.passed if verified else KycSignalStatus.failed

    await upsert_signal(
        session,
        kyc_job_id=job.id,
        signal_type=KycSignalType.otp,
        status_value=signal_status,
        result_data={
            "completed": True,
            "verified": verified,
            "email": email,
            "details": message,
            "attempts_remaining": int(payload.get("attempts_remaining", 0) or 0),
            "raw_response": payload,
        },
    )
    await session.commit()

    if status_code >= 400:
        return VerifyOtpResponse(verified=False, message=message)

    return VerifyOtpResponse(verified=verified, message=message)


@app.post("/kyc/submit-device", response_model=SubmitDeviceResponse)
async def submit_device(
    request: SubmitDeviceRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> SubmitDeviceResponse:
    job = await get_job_for_user(session, request.kyc_job_id, current_user.id)
    status_code, payload = await call_json_service(
        "POST",
        f"{DEVICE_SERVICE_URL}/device/fingerprint",
        json={
            "user_id": str(current_user.id),
            "kyc_job_id": str(job.id),
            "signals": request.signals,
        },
    )

    if status_code >= 400:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=payload.get("detail") or payload.get("message") or "Device fingerprint service failed.",
        )

    is_trusted = bool(payload.get("is_trusted", False))
    await upsert_signal(
        session,
        kyc_job_id=job.id,
        signal_type=KycSignalType.device_fingerprint,
        status_value=KycSignalStatus.passed if is_trusted else KycSignalStatus.failed,
        result_data={
            "completed": True,
            "is_trusted": is_trusted,
            "risk_flags": payload.get("risk_flags", []) or [],
            "fingerprint_hash": payload.get("fingerprint_hash", ""),
            "device_type": payload.get("device_type", ""),
            "confidence": payload.get("confidence", 0.0),
            "details": (
                "Trusted device." if is_trusted else "Device fingerprint flagged for review."
            ),
            "raw_response": payload,
        },
    )
    await session.commit()

    return SubmitDeviceResponse(
        fingerprint_hash=str(payload.get("fingerprint_hash", "")),
        is_trusted=is_trusted,
    )


@app.post("/kyc/finalise", response_model=FinaliseKycResponse)
async def finalise_kyc_route(
    request: FinaliseKycRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> FinaliseKycResponse:
    job = await get_job_for_user(session, request.kyc_job_id, current_user.id)
    await queue_task(
        session,
        job,
        task_name="orchestrator.finalise_kyc",
        args=[str(job.id)],
    )
    return FinaliseKycResponse(
        message="Results are being processed. If email delivery is configured, the report will be emailed to you."
    )


@app.get("/kyc/status/{kyc_job_id}", response_model=KycStatusResponse)
async def get_kyc_status(
    kyc_job_id: str,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> KycStatusResponse:
    job = await get_job_for_user(session, kyc_job_id, current_user.id)
    signals_result = await session.execute(
        select(KycSignal)
        .where(KycSignal.kyc_job_id == job.id)
        .order_by(KycSignal.created_at.asc())
    )
    raw_signals = list(signals_result.scalars().all())
    signal_by_type = {signal.signal_type: signal for signal in raw_signals}
    signals = [signal_by_type[signal_type] for signal_type in SIGNAL_ORDER if signal_type in signal_by_type]
    signals_completed = sum(1 for signal in signals if signal.status != KycSignalStatus.pending)

    return KycStatusResponse(
        kyc_job_id=str(job.id),
        status=job.status.value,
        signals_completed=signals_completed,
        signals_total=SIGNALS_TOTAL,
        email_sent=bool(job.email_sent),
        score=job.score,
        score_band=job.score_band.value if job.score_band else None,
        completed_at=job.completed_at,
        pdf_unlock_scheme=job.pdf_unlock_scheme,
        ready_for_finalise=are_signals_ready_for_finalise(signals),
        signals=[build_signal_summary(signal) for signal in signals],
    )


@app.get("/kyc/report/{kyc_job_id}/download")
async def download_kyc_report(
    kyc_job_id: str,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
):
    job = await get_job_for_user(session, kyc_job_id, current_user.id)
    if not job.completed_at:
        raise HTTPException(status_code=400, detail="KYC job is not completed yet.")

    suffix = str(job.id).replace("-", "")[:6].upper()
    kyc_reference = f"KYC-{job.completed_at.year}-{suffix}"
    
    pdf_path = REPO_ROOT / "scratch" / "reports" / f"KYC_Report_{kyc_reference}.pdf"
    if not pdf_path.exists():
        raise HTTPException(status_code=404, detail="PDF report not found on disk.")
        
    return FileResponse(
        path=pdf_path,
        media_type="application/pdf",
        filename=pdf_path.name
    )


@app.get("/kyc/jobs", response_model=list[KycJobSummary])
async def list_kyc_jobs(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> list[KycJobSummary]:
    """Return all KYC sessions ever started by the current user, newest first."""
    result = await session.execute(
        select(KycJob)
        .where(KycJob.user_id == current_user.id)
        .order_by(KycJob.created_at.desc())
    )
    jobs = result.scalars().all()

    summaries: list[KycJobSummary] = []
    for job in jobs:
        sigs_result = await session.execute(
            select(KycSignal).where(KycSignal.kyc_job_id == job.id)
        )
        sigs = sigs_result.scalars().all()
        completed_count = sum(1 for s in sigs if s.status != KycSignalStatus.pending)
        summaries.append(
            KycJobSummary(
                kyc_job_id=str(job.id),
                status=job.status.value,
                score=job.score,
                score_band=job.score_band.value if job.score_band else None,
                signals_completed=completed_count,
                signals_total=SIGNALS_TOTAL,
                created_at=job.created_at,
                completed_at=job.completed_at,
            )
        )
    return summaries


@app.post("/kyc/reset", response_model=KycResetResponse)
async def reset_kyc(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> KycResetResponse:
    """Delete ALL KYC jobs for this user so they can start a completely fresh workflow.
    Signals and device fingerprints are cascade-deleted by the database.
    Previous PDF reports on disk are NOT removed (they remain as an audit trail).
    """
    result = await session.execute(
        select(KycJob).where(KycJob.user_id == current_user.id)
    )
    jobs = result.scalars().all()
    jobs_deleted = len(jobs)

    for job in jobs:
        await session.delete(job)

    await session.commit()
    logger.info(
        "KYC reset for user %s — deleted %d job(s).",
        current_user.id,
        jobs_deleted,
    )
    return KycResetResponse(
        message=f"KYC history cleared. {jobs_deleted} session(s) deleted. You can now start a fresh verification.",
        jobs_deleted=jobs_deleted,
    )

async def get_admin_user(current_user: User = Depends(get_current_user)) -> User:
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required.",
        )
    return current_user


@app.get("/admin/reviews", response_model=list[AdminReviewResponse])
async def list_admin_reviews(
    admin: User = Depends(get_admin_user),
    session: AsyncSession = Depends(get_db_session),
) -> list[AdminReviewResponse]:
    result = await session.execute(
        select(KycJob)
        .where(KycJob.status == KycJobStatus.review)
        .order_by(KycJob.created_at.desc())
    )
    jobs = result.scalars().all()

    reviews = []
    for job in jobs:
        signals_result = await session.execute(
            select(KycSignal).where(KycSignal.kyc_job_id == job.id)
        )
        signals = signals_result.scalars().all()
        user_result = await session.execute(select(User).where(User.id == job.user_id))
        user = user_result.scalar_one_or_none()

        reviews.append(
            AdminReviewResponse(
                kyc_job_id=str(job.id),
                applicant=user.full_name if user else "Unknown",
                risk_band=job.score_band.value if job.score_band else "unverified",
                score=job.score,
                status=job.status.value,
                reason="Requires manual verification of signals." if job.score and job.score < 70 else "Signal failure flagged for review.",
                submitted_at=job.created_at.isoformat(),
                notes=(job.pdf_unlock_scheme or "").splitlines() if job.pdf_unlock_scheme else [],
                signals=[build_signal_summary(s) for s in signals],
            )
        )
    return reviews


@app.post("/admin/resolve")
async def resolve_kyc(
    request: AdminDecisionRequest,
    admin: User = Depends(get_admin_user),
    session: AsyncSession = Depends(get_db_session),
):
    job_uuid = parse_uuid(request.kyc_job_id, "kyc_job_id")
    result = await session.execute(select(KycJob).where(KycJob.id == job_uuid))
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    job.status = KycJobStatus.completed if request.decision == "approved" else KycJobStatus.failed
    job.completed_at = func.now()
    if request.note:
        # Simple implementation: append note to a hidden field or just log it
        # For now we'll just commit the decision
        pass

    await session.commit()
    return {"message": f"Job {request.decision} successfully."}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("orchestrator.main:app", host="0.0.0.0", port=8000, reload=False)
