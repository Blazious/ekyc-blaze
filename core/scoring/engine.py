from __future__ import annotations

import re
from typing import Any

from core.scoring.schemas import ScoringResult


MAX_POINTS = {
    "ocr": 25,
    "face_match": 20,
    "mpesa": 20,
    "otp": 15,
    "device_fingerprint": 10,
    "profile": 10,
}

SIGNAL_ORDER = (
    "ocr",
    "face_match",
    "mpesa",
    "otp",
    "device_fingerprint",
    "profile",
)

PDF_UNLOCK_SCHEME = "last4_id_number"


class ScoringEngine:
    def score(self, signals: dict[str, Any]) -> ScoringResult:
        normalized_signals = signals or {}
        breakdown = {
            "ocr": self._score_ocr(normalized_signals.get("ocr", {})),
            "face_match": self._score_face_match(normalized_signals.get("face_match", {})),
            "mpesa": self._score_mpesa(normalized_signals.get("mpesa", {})),
            "otp": self._score_otp(normalized_signals.get("otp", {})),
            "device_fingerprint": self._score_device_fingerprint(
                normalized_signals.get("device_fingerprint", {})
            ),
            "profile": self._score_profile(normalized_signals.get("profile", {})),
        }

        total_score = sum(breakdown.values())
        signals_completed = sum(
            1 for signal_name in SIGNAL_ORDER if self._is_completed(normalized_signals.get(signal_name, {}))
        )
        signals_skipped = len(SIGNAL_ORDER) - signals_completed
        signals_passed = sum(1 for points in breakdown.values() if points > 0)
        improvement_possible = max(0, sum(MAX_POINTS.values()) - total_score)
        score_band = self._score_band(total_score)
        pdf_unlock_code = self._derive_pdf_unlock_code(normalized_signals.get("ocr", {}))

        return ScoringResult(
            total_score=total_score,
            score_band=score_band,
            signal_breakdown=breakdown,
            signals_passed=signals_passed,
            signals_completed=signals_completed,
            signals_skipped=signals_skipped,
            improvement_possible=improvement_possible,
            pdf_unlock_code=pdf_unlock_code,
            pdf_unlock_scheme=PDF_UNLOCK_SCHEME,
        )

    @staticmethod
    def _is_completed(signal: dict[str, Any]) -> bool:
        return bool(signal.get("completed", False))

    def _score_ocr(self, signal: dict[str, Any]) -> int:
        if not self._is_completed(signal):
            return 0

        confidence = float(signal.get("confidence", 0.0) or 0.0)
        if bool(signal.get("passed", False)) and confidence <= 0:
            return 20
        if confidence >= 0.9:
            return 25
        if confidence >= 0.7:
            return 20
        if confidence >= 0.5:
            return 10
        return 0

    def _score_face_match(self, signal: dict[str, Any]) -> int:
        if not self._is_completed(signal):
            return 0

        similarity = float(signal.get("similarity", 0.0) or 0.0)
        passed = bool(signal.get("passed", False))
        if passed and similarity >= 0.80:
            return 20
        if passed and similarity >= 0.65:
            return 15
        return 0

    def _score_mpesa(self, signal: dict[str, Any]) -> int:
        if not self._is_completed(signal):
            return 0

        both_match = bool(signal.get("both_match", False))
        name_match = bool(signal.get("name_match", False))
        phone_match = bool(signal.get("phone_match", False))

        if both_match:
            return 20
        if name_match:
            return 10
        if phone_match:
            return 8
        return 0

    def _score_otp(self, signal: dict[str, Any]) -> int:
        if not self._is_completed(signal):
            return 0
        return 15 if bool(signal.get("verified", False)) else 0

    def _score_device_fingerprint(self, signal: dict[str, Any]) -> int:
        if not self._is_completed(signal):
            return 0

        is_trusted = bool(signal.get("is_trusted", False))
        risk_flags = signal.get("risk_flags") or []

        if not is_trusted:
            return 0
        if not risk_flags:
            return 10
        return 6

    def _score_profile(self, signal: dict[str, Any]) -> int:
        if not self._is_completed(signal):
            return 0

        has_name = bool(signal.get("has_name", False))
        has_phone = bool(signal.get("has_phone", False))
        has_email = bool(signal.get("has_email", False))

        if has_name and has_phone and has_email:
            return 10
        if has_name and has_phone:
            return 7
        if has_name:
            return 3
        return 0

    @staticmethod
    def _score_band(total_score: int) -> str:
        if total_score >= 80:
            return "verified"
        if total_score >= 60:
            return "partial"
        if total_score >= 40:
            return "low"
        return "unverified"

    @staticmethod
    def _derive_pdf_unlock_code(ocr_signal: dict[str, Any]) -> str:
        raw_id = str(ocr_signal.get("id_number", "") or "")
        digits = re.sub(r"\D", "", raw_id)
        return digits[-4:] if digits else ""
