from __future__ import annotations

import asyncio
import base64
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx
from dotenv import load_dotenv
from sqlalchemy import select

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

load_dotenv(Path(__file__).resolve().parent / ".env")

from core.database.database import get_session
from core.database.models import KycJob, KycJobStatus, KycScoreBand, KycSignal, KycSignalStatus, KycSignalType, User
from core.mailer import KYCEmailPayload, KYCMailer
from core.pdf_generator import KYCReportData, KYCReportGenerator
from core.scoring import ScoringEngine
from orchestrator.celery_app import celery_app


OCR_SERVICE_URL = os.getenv("OCR_SERVICE_URL", "http://localhost:8001")
FACE_SERVICE_URL = os.getenv("FACE_SERVICE_URL", "http://localhost:8002")
MPESA_SERVICE_URL = os.getenv("MPESA_SERVICE_URL", "http://localhost:8003")
OTP_SERVICE_URL = os.getenv("OTP_SERVICE_URL", "http://localhost:8004")
DEVICE_SERVICE_URL = os.getenv("DEVICE_SERVICE_URL", "http://localhost:8005")
HTTP_TIMEOUT = float(os.getenv("ORCHESTRATOR_HTTP_TIMEOUT", "90"))
FACE_MATCH_PASS_THRESHOLD = float(os.getenv("FACE_MATCH_PASS_THRESHOLD", "0.65"))


def _decode_bytes(payload: str) -> bytes:
    return base64.b64decode(payload.encode("utf-8"))


def _enum_signal_type(signal_type: str | KycSignalType) -> KycSignalType:
    if isinstance(signal_type, KycSignalType):
        return signal_type
    return KycSignalType(signal_type)


async def _get_job(session, kyc_job_id: UUID) -> KycJob | None:
    result = await session.execute(select(KycJob).where(KycJob.id == kyc_job_id))
    return result.scalar_one_or_none()


async def _get_user(session, user_id: UUID) -> User | None:
    result = await session.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def _get_signal(session, kyc_job_id: UUID, signal_type: str | KycSignalType) -> KycSignal | None:
    result = await session.execute(
        select(KycSignal)
        .where(KycSignal.kyc_job_id == kyc_job_id)
        .where(KycSignal.signal_type == _enum_signal_type(signal_type))
    )
    return result.scalar_one_or_none()


async def _upsert_signal(
    session,
    *,
    kyc_job_id: UUID,
    signal_type: str | KycSignalType,
    status: str | KycSignalStatus,
    result_data: dict[str, Any],
    score_awarded: int | None = None,
) -> KycSignal:
    signal = await _get_signal(session, kyc_job_id, signal_type)
    if signal is None:
        signal = KycSignal(
            kyc_job_id=kyc_job_id,
            signal_type=_enum_signal_type(signal_type),
            status=KycSignalStatus(status) if isinstance(status, str) else status,
            score_awarded=score_awarded or 0,
            result_data=result_data,
        )
        session.add(signal)
        return signal

    signal.status = KycSignalStatus(status) if isinstance(status, str) else status
    signal.result_data = result_data
    if score_awarded is not None:
        signal.score_awarded = score_awarded
    return signal


async def _mark_job_failed(kyc_job_id: str, error_message: str) -> None:
    try:
        job_uuid = UUID(kyc_job_id)
    except ValueError:
        return

    async with get_session() as session:
        job = await _get_job(session, job_uuid)
        if job is None:
            return

        job.status = KycJobStatus.failed
        await session.commit()


async def _call_ocr_service(
    doc_bytes: bytes,
    doc_type: str,
    document_filename: str = "document.jpg",
    document_content_type: str = "application/octet-stream",
) -> dict[str, Any]:
    files = {
        "file": (document_filename, doc_bytes, document_content_type),
    }
    data = {"doc_type": doc_type}
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
        try:
            response = await client.post(f"{OCR_SERVICE_URL}/extract", files=files, data=data)
        except httpx.HTTPError as exc:
            return {"success": False, "error": str(exc)}

    try:
        payload = response.json()
    except ValueError:
        payload = {"success": False, "error": response.text}

    if response.status_code >= 400:
        payload.setdefault("success", False)
        payload.setdefault("error", f"OCR service returned HTTP {response.status_code}.")
    return payload


async def _call_face_service(
    doc_bytes: bytes,
    selfie_bytes: bytes,
) -> dict[str, Any]:
    files = {
        "document": ("document.jpg", doc_bytes, "application/octet-stream"),
        "selfie": ("selfie.jpg", selfie_bytes, "application/octet-stream"),
    }
    endpoint = "/liveness-compare"

    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
        try:
            response = await client.post(f"{FACE_SERVICE_URL}{endpoint}", files=files)
        except httpx.HTTPError as exc:
            return {"match": False, "error": str(exc)}

    try:
        payload = response.json()
    except ValueError:
        payload = {"match": False, "error": response.text}

    if response.status_code >= 400:
        payload.setdefault("match", False)
        payload.setdefault("error", f"Face matching service returned HTTP {response.status_code}.")
    return payload


async def _call_mpesa_service(pdf_bytes: bytes, expected_name: str, expected_phone: str) -> dict[str, Any]:
    files = {
        "statement": ("statement.pdf", pdf_bytes, "application/pdf"),
    }
    data = {
        "expected_name": expected_name,
        "expected_phone": expected_phone,
    }
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
        try:
            response = await client.post(f"{MPESA_SERVICE_URL}/mpesa/parse", files=files, data=data)
        except httpx.HTTPError as exc:
            return {"success": False, "error": str(exc)}

    try:
        payload = response.json()
    except ValueError:
        payload = {"success": False, "error": response.text}

    if response.status_code >= 400:
        payload.setdefault("success", False)
        payload.setdefault("error", f"M-Pesa service returned HTTP {response.status_code}.")
    return payload


def _extract_ocr_fields(ocr_payload: dict[str, Any]) -> dict[str, Any]:
    extracted = ocr_payload.get("extracted_data") or ocr_payload.get("fields") or {}
    return extracted if isinstance(extracted, dict) else {}


def _build_ocr_signal_result(ocr_payload: dict[str, Any], doc_type: str) -> tuple[KycSignalStatus, dict[str, Any]]:
    extracted = _extract_ocr_fields(ocr_payload)
    confidence = float(ocr_payload.get("confidence", 0.0) or 0.0)
    completed = bool(ocr_payload)
    provider_success = bool(ocr_payload.get("success", True))
    extracted_has_values = any(
        value not in (None, "", [], {})
        for value in extracted.values()
    )
    # Some OCR providers (including current Mindee integration) may not expose confidence
    # for every field even when extraction itself succeeded.
    passed = provider_success and (confidence >= 0.5 or extracted_has_values)
    status = KycSignalStatus.passed if passed else KycSignalStatus.failed
    if ocr_payload.get("error"):
        details = str(ocr_payload["error"])
    elif extracted_has_values and confidence <= 0:
        details = "OCR extraction completed; provider confidence was not returned."
    else:
        details = f"OCR confidence {confidence:.0%}."
    full_name = extracted.get("full_name")
    if not full_name:
        pieces = [str(extracted.get("given_names", "") or "").strip(), str(extracted.get("surname", "") or "").strip()]
        full_name = " ".join(piece for piece in pieces if piece).strip()

    return status, {
        "completed": completed,
        "passed": passed,
        "confidence": confidence,
        "details": details,
        "doc_type": doc_type,
        "full_name": full_name or "",
        "id_number": extracted.get("id_number") or extracted.get("license_number") or "",
        "date_of_birth": extracted.get("date_of_birth") or "",
        "issuing_district": extracted.get("issuing_district") or "",
        "raw_response": ocr_payload,
    }


def _build_face_signal_result(face_payload: dict[str, Any]) -> tuple[KycSignalStatus, dict[str, Any]]:
    similarity = float(face_payload.get("similarity", 0.0) or 0.0)
    liveness_checked = bool(face_payload.get("liveness_checked", False))
    liveness_passed = bool(face_payload.get("liveness_passed", False))
    passed = similarity >= FACE_MATCH_PASS_THRESHOLD and (not liveness_checked or liveness_passed)
    status = KycSignalStatus.passed if passed else KycSignalStatus.failed
    details = f"Face similarity {similarity:.0%}."

    return status, {
        "completed": True,
        "passed": passed,
        "similarity": similarity,
        "threshold": FACE_MATCH_PASS_THRESHOLD,
        "liveness_checked": liveness_checked,
        "liveness_passed": liveness_passed,
        "liveness": face_payload.get("liveness", {}),
        "details": details,
        "raw_response": face_payload,
    }


def _build_mpesa_signal_result(mpesa_payload: dict[str, Any]) -> tuple[KycSignalStatus, dict[str, Any]]:
    both_match = bool(mpesa_payload.get("both_match", False))
    name_match = bool(mpesa_payload.get("name_match", False))
    phone_match = bool(mpesa_payload.get("phone_match", False))
    status = KycSignalStatus.passed if both_match else KycSignalStatus.failed
    details = mpesa_payload.get("error") or (
        f"Name match={name_match}, phone match={phone_match}."
    )

    return status, {
        "completed": bool(mpesa_payload),
        "name_match": name_match,
        "phone_match": phone_match,
        "both_match": both_match,
        "details": details,
        "extracted_name": mpesa_payload.get("extracted_name", ""),
        "extracted_phone": mpesa_payload.get("extracted_phone", ""),
        "raw_response": mpesa_payload,
    }


def _build_signals_input(signal_rows: list[KycSignal]) -> dict[str, Any]:
    defaults = {
        "ocr": {"completed": False, "confidence": 0.0, "passed": False},
        "face_match": {"completed": False, "similarity": 0.0, "passed": False},
        "mpesa": {"completed": False, "name_match": False, "phone_match": False, "both_match": False},
        "otp": {"completed": False, "verified": False},
        "device_fingerprint": {"completed": False, "is_trusted": False, "risk_flags": []},
        "profile": {"completed": False, "has_name": False, "has_phone": False, "has_email": False},
    }

    for signal in signal_rows:
        signal_name = signal.signal_type.value
        defaults[signal_name] = {**defaults.get(signal_name, {}), **(signal.result_data or {})}

    return defaults


def _derive_signal_status(result_data: dict[str, Any], score_awarded: int) -> KycSignalStatus:
    if not bool(result_data.get("completed", False)):
        return KycSignalStatus.skipped
    return KycSignalStatus.passed if score_awarded > 0 else KycSignalStatus.failed


def _signal_details(signal_type: str, result_data: dict[str, Any], score_awarded: int) -> str:
    if not result_data.get("completed", False):
        return "This verification signal was not completed."

    if signal_type == "ocr":
        existing_details = str(result_data.get("details", "") or "").strip()
        if existing_details and not existing_details.startswith("OCR confidence"):
            return existing_details
        if bool(result_data.get("passed", False)) and float(result_data.get("confidence", 0.0) or 0.0) <= 0:
            return "OCR extraction completed, but provider confidence was not returned."
        return f"OCR confidence {float(result_data.get('confidence', 0.0) or 0.0):.0%}."
    if signal_type == "face_match":
        return f"Face similarity {float(result_data.get('similarity', 0.0) or 0.0):.0%}."
    if signal_type == "mpesa":
        return (
            f"Name match={bool(result_data.get('name_match', False))}, "
            f"phone match={bool(result_data.get('phone_match', False))}."
        )
    if signal_type == "otp":
        return "OTP verification completed successfully." if result_data.get("verified") else "OTP verification failed."
    if signal_type == "device_fingerprint":
        flags = result_data.get("risk_flags") or []
        return "Trusted device with no risk flags." if not flags else f"Device risk flags: {', '.join(flags)}."
    if signal_type == "profile":
        return (
            f"Profile completeness - name={bool(result_data.get('has_name', False))}, "
            f"phone={bool(result_data.get('has_phone', False))}, "
            f"email={bool(result_data.get('has_email', False))}."
        )
    return result_data.get("details", "") or f"{signal_type} awarded {score_awarded} points."


def _build_kyc_reference(job: KycJob) -> str:
    created_at = job.created_at or datetime.utcnow()
    suffix = str(job.id).replace("-", "")[:6].upper()
    return f"KYC-{created_at.year}-{suffix}"


def _resolve_unlock_code(signals_input: dict[str, Any], user: User, scoring_result) -> tuple[str, str]:
    unlock_code = scoring_result.pdf_unlock_code
    unlock_scheme = scoring_result.pdf_unlock_scheme
    if unlock_code:
        return unlock_code, unlock_scheme

    phone_digits = "".join(character for character in (user.phone_number or "") if character.isdigit())
    if len(phone_digits) >= 4:
        return phone_digits[-4:], "last4_phone_number"

    fallback = str(user.id).replace("-", "")[-4:]
    return fallback, "last4_user_reference"


@celery_app.task(name="orchestrator.run_ocr_and_face_match")
def run_ocr_and_face_match(
    kyc_job_id: str,
    doc_bytes: str,
    selfie_bytes: str,
    doc_type: str,
    document_filename: str = "document.jpg",
    document_content_type: str = "application/octet-stream",
) -> dict[str, Any]:
    try:
        return asyncio.run(
            _run_ocr_and_face_match_async(
                kyc_job_id,
                doc_bytes,
                selfie_bytes,
                doc_type,
                document_filename,
                document_content_type,
            )
        )
    except Exception as exc:
        asyncio.run(_mark_job_failed(kyc_job_id, str(exc)))
        raise


async def _run_ocr_and_face_match_async(
    kyc_job_id: str,
    doc_bytes: str,
    selfie_bytes: str,
    doc_type: str,
    document_filename: str = "document.jpg",
    document_content_type: str = "application/octet-stream",
) -> dict[str, Any]:
    job_uuid = UUID(kyc_job_id)
    document_bytes = _decode_bytes(doc_bytes)
    selfie_image_bytes = _decode_bytes(selfie_bytes)

    async with get_session() as session:
        job = await _get_job(session, job_uuid)
        if job is None:
            raise ValueError("KYC job not found.")

        job.status = KycJobStatus.processing
        await session.commit()

    ocr_payload, face_payload = await asyncio.gather(
        _call_ocr_service(
            document_bytes,
            doc_type,
            document_filename=document_filename,
            document_content_type=document_content_type,
        ),
        _call_face_service(
            document_bytes,
            selfie_image_bytes,
        ),
    )

    async with get_session() as session:
        ocr_status, ocr_result_data = _build_ocr_signal_result(ocr_payload, doc_type)
        face_status, face_result_data = _build_face_signal_result(face_payload)

        await _upsert_signal(
            session,
            kyc_job_id=job_uuid,
            signal_type=KycSignalType.ocr,
            status=ocr_status,
            result_data=ocr_result_data,
        )
        await _upsert_signal(
            session,
            kyc_job_id=job_uuid,
            signal_type=KycSignalType.face_match,
            status=face_status,
            result_data=face_result_data,
        )
        await session.commit()

    return {"ocr": ocr_payload, "face_match": face_payload}


@celery_app.task(name="orchestrator.run_mpesa_check")
def run_mpesa_check(kyc_job_id: str, pdf_bytes: str) -> dict[str, Any]:
    try:
        return asyncio.run(_run_mpesa_check_async(kyc_job_id, pdf_bytes))
    except Exception as exc:
        asyncio.run(_mark_job_failed(kyc_job_id, str(exc)))
        raise


async def _run_mpesa_check_async(kyc_job_id: str, pdf_bytes: str) -> dict[str, Any]:
    job_uuid = UUID(kyc_job_id)
    statement_bytes = _decode_bytes(pdf_bytes)

    async with get_session() as session:
        job = await _get_job(session, job_uuid)
        if job is None:
            raise ValueError("KYC job not found.")

        user = await _get_user(session, job.user_id)
        if user is None:
            raise ValueError("User not found.")

        job.status = KycJobStatus.processing
        await session.commit()

    mpesa_payload = await _call_mpesa_service(
        statement_bytes,
        expected_name=user.full_name or "",
        expected_phone=user.phone_number or "",
    )

    async with get_session() as session:
        status_value, result_data = _build_mpesa_signal_result(mpesa_payload)
        await _upsert_signal(
            session,
            kyc_job_id=job_uuid,
            signal_type=KycSignalType.mpesa,
            status=status_value,
            result_data=result_data,
        )
        await session.commit()

    return mpesa_payload


@celery_app.task(name="orchestrator.finalise_kyc")
def finalise_kyc(kyc_job_id: str) -> dict[str, Any]:
    try:
        return asyncio.run(_finalise_kyc_async(kyc_job_id))
    except Exception as exc:
        asyncio.run(_mark_job_failed(kyc_job_id, str(exc)))
        raise


async def _finalise_kyc_async(kyc_job_id: str) -> dict[str, Any]:
    job_uuid = UUID(kyc_job_id)

    async with get_session() as session:
        job = await _get_job(session, job_uuid)
        if job is None:
            raise ValueError("KYC job not found.")

        user = await _get_user(session, job.user_id)
        if user is None:
            raise ValueError("User not found.")

        signal_result = await session.execute(
            select(KycSignal)
            .where(KycSignal.kyc_job_id == job_uuid)
            .order_by(KycSignal.created_at.asc())
        )
        signal_rows = list(signal_result.scalars().all())

        signals_input = _build_signals_input(signal_rows)
        scoring_engine = ScoringEngine()
        scoring_result = scoring_engine.score(signals_input)

        for signal in signal_rows:
            signal_name = signal.signal_type.value
            score_awarded = scoring_result.signal_breakdown.get(signal_name, 0)
            signal.score_awarded = score_awarded
            signal.result_data = {
                **(signal.result_data or {}),
                "details": _signal_details(signal_name, signal.result_data or {}, score_awarded),
            }
            signal.status = _derive_signal_status(signal.result_data, score_awarded)

        unlock_code, unlock_scheme = _resolve_unlock_code(signals_input, user, scoring_result)
        job.score = scoring_result.total_score
        job.score_band = KycScoreBand(scoring_result.score_band)
        job.pdf_unlock_code = unlock_code
        job.pdf_unlock_scheme = unlock_scheme
        
        # Decide if job needs manual review based on total score or specific failures
        if job.score >= 70:
            job.status = KycJobStatus.completed
        else:
            job.status = KycJobStatus.review
            
        job.completed_at = datetime.utcnow()

        kyc_reference = _build_kyc_reference(job)
        ocr_data = signals_input.get("ocr", {})
        report_data = KYCReportData(
            kyc_reference=kyc_reference,
            user_full_name=user.full_name or "",
            user_email=user.email,
            completed_at=job.completed_at,
            total_score=scoring_result.total_score,
            score_band=scoring_result.score_band,
            pdf_unlock_code=unlock_code,
            pdf_unlock_scheme=unlock_scheme,
            signals={
                "ocr": {
                    "status": next(
                        signal.status.value for signal in signal_rows if signal.signal_type == KycSignalType.ocr
                    ),
                    "score_awarded": scoring_result.signal_breakdown["ocr"],
                    "details": next(
                        signal.result_data.get("details", "")
                        for signal in signal_rows
                        if signal.signal_type == KycSignalType.ocr
                    ),
                },
                "face_match": {
                    "status": next(
                        signal.status.value for signal in signal_rows if signal.signal_type == KycSignalType.face_match
                    ),
                    "score_awarded": scoring_result.signal_breakdown["face_match"],
                    "details": next(
                        signal.result_data.get("details", "")
                        for signal in signal_rows
                        if signal.signal_type == KycSignalType.face_match
                    ),
                },
                "mpesa": {
                    "status": next(
                        signal.status.value for signal in signal_rows if signal.signal_type == KycSignalType.mpesa
                    ),
                    "score_awarded": scoring_result.signal_breakdown["mpesa"],
                    "details": next(
                        signal.result_data.get("details", "")
                        for signal in signal_rows
                        if signal.signal_type == KycSignalType.mpesa
                    ),
                },
                "otp": {
                    "status": next(
                        signal.status.value for signal in signal_rows if signal.signal_type == KycSignalType.otp
                    ),
                    "score_awarded": scoring_result.signal_breakdown["otp"],
                    "details": next(
                        signal.result_data.get("details", "")
                        for signal in signal_rows
                        if signal.signal_type == KycSignalType.otp
                    ),
                },
                "device": {
                    "status": next(
                        signal.status.value
                        for signal in signal_rows
                        if signal.signal_type == KycSignalType.device_fingerprint
                    ),
                    "score_awarded": scoring_result.signal_breakdown["device_fingerprint"],
                    "details": next(
                        signal.result_data.get("details", "")
                        for signal in signal_rows
                        if signal.signal_type == KycSignalType.device_fingerprint
                    ),
                },
                "profile": {
                    "status": next(
                        signal.status.value for signal in signal_rows if signal.signal_type == KycSignalType.profile
                    ),
                    "score_awarded": scoring_result.signal_breakdown["profile"],
                    "details": next(
                        signal.result_data.get("details", "")
                        for signal in signal_rows
                        if signal.signal_type == KycSignalType.profile
                    ),
                },
            },
            ocr_extracted={
                "full_name": str(ocr_data.get("full_name", "") or ""),
                "id_number": str(ocr_data.get("id_number", "") or ""),
                "date_of_birth": str(ocr_data.get("date_of_birth", "") or ""),
                "issuing_district": str(ocr_data.get("issuing_district", "") or ""),
            },
        )

        report_generator = KYCReportGenerator()
        pdf_bytes = report_generator.generate(report_data)

        reports_dir = REPO_ROOT / "scratch" / "reports"
        reports_dir.mkdir(parents=True, exist_ok=True)
        pdf_path = reports_dir / f"KYC_Report_{kyc_reference}.pdf"
        pdf_path.write_bytes(pdf_bytes)

        await session.commit()

        mailer = KYCMailer()
        try:
            email_sent = mailer.send_results(
                KYCEmailPayload(
                    to_email=user.email,
                    to_name=user.full_name or "Customer",
                    kyc_reference=kyc_reference,
                    score_band=scoring_result.score_band,
                    pdf_bytes=pdf_bytes,
                    pdf_unlock_scheme=unlock_scheme,
                    pdf_filename=f"KYC_Report_{kyc_reference}.pdf",
                )
            )
        except Exception as exc:
            print(f"Failed to deliver KYC results email: {exc}")
            email_sent = False

        job.email_sent = email_sent
        await session.commit()

    return {
        "kyc_job_id": kyc_job_id,
        "status": job.status.value,
        "email_sent": email_sent,
        "score_band": scoring_result.score_band,
    }
