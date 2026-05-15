from __future__ import annotations

import unittest

from core.scoring.engine import ScoringEngine


class ScoringEngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = ScoringEngine()

    def test_verified_score_band(self) -> None:
        result = self.engine.score(
            {
                "ocr": {
                    "completed": True,
                    "confidence": 0.95,
                    "passed": True,
                    "id_number": "A12-3456-7890",
                },
                "face_match": {"completed": True, "similarity": 0.84, "passed": True},
                "mpesa": {
                    "completed": True,
                    "name_match": True,
                    "phone_match": True,
                    "both_match": True,
                },
                "otp": {"completed": True, "verified": True},
                "device_fingerprint": {
                    "completed": True,
                    "is_trusted": True,
                    "risk_flags": [],
                },
                "profile": {
                    "completed": True,
                    "has_name": True,
                    "has_phone": True,
                    "has_email": True,
                },
            }
        )

        self.assertEqual(result.total_score, 100)
        self.assertEqual(result.score_band, "verified")
        self.assertEqual(result.signal_breakdown["ocr"], 25)
        self.assertEqual(result.signals_passed, 6)
        self.assertEqual(result.signals_completed, 6)
        self.assertEqual(result.signals_skipped, 0)
        self.assertEqual(result.improvement_possible, 0)
        self.assertEqual(result.pdf_unlock_code, "7890")
        self.assertEqual(result.pdf_unlock_scheme, "last4_id_number")

    def test_partial_score_band(self) -> None:
        result = self.engine.score(
            {
                "ocr": {"completed": True, "confidence": 0.72, "passed": True},
                "face_match": {"completed": True, "similarity": 0.69, "passed": True},
                "mpesa": {
                    "completed": True,
                    "name_match": True,
                    "phone_match": False,
                    "both_match": False,
                },
                "otp": {"completed": True, "verified": True},
                "device_fingerprint": {
                    "completed": True,
                    "is_trusted": False,
                    "risk_flags": ["shared_device"],
                },
                "profile": {
                    "completed": True,
                    "has_name": False,
                    "has_phone": False,
                    "has_email": False,
                },
            }
        )

        self.assertEqual(result.total_score, 60)
        self.assertEqual(result.score_band, "partial")
        self.assertEqual(
            result.signal_breakdown,
            {
                "ocr": 20,
                "face_match": 15,
                "mpesa": 10,
                "otp": 15,
                "device_fingerprint": 0,
                "profile": 0,
            },
        )
        self.assertEqual(result.signals_passed, 4)
        self.assertEqual(result.signals_completed, 6)
        self.assertEqual(result.signals_skipped, 0)
        self.assertEqual(result.improvement_possible, 40)

    def test_low_score_band(self) -> None:
        result = self.engine.score(
            {
                "ocr": {"completed": True, "confidence": 0.55, "passed": False},
                "face_match": {"completed": True, "similarity": 0.50, "passed": False},
                "mpesa": {
                    "completed": True,
                    "name_match": False,
                    "phone_match": True,
                    "both_match": False,
                },
                "otp": {"completed": False, "verified": False},
                "device_fingerprint": {
                    "completed": True,
                    "is_trusted": True,
                    "risk_flags": ["minor_timezone_mismatch"],
                },
                "profile": {
                    "completed": True,
                    "has_name": True,
                    "has_phone": False,
                    "has_email": False,
                },
            }
        )

        self.assertEqual(result.total_score, 27)
        self.assertEqual(result.score_band, "unverified")
        self.assertEqual(result.signals_completed, 5)
        self.assertEqual(result.signals_skipped, 1)

        low_result = self.engine.score(
            {
                "ocr": {"completed": True, "confidence": 0.72, "passed": True},
                "face_match": {"completed": True, "similarity": 0.66, "passed": True},
                "mpesa": {
                    "completed": True,
                    "name_match": False,
                    "phone_match": True,
                    "both_match": False,
                },
                "otp": {"completed": False, "verified": False},
                "device_fingerprint": {
                    "completed": False,
                    "is_trusted": False,
                    "risk_flags": [],
                },
                "profile": {
                    "completed": True,
                    "has_name": True,
                    "has_phone": False,
                    "has_email": False,
                },
            }
        )

        self.assertEqual(low_result.total_score, 46)
        self.assertEqual(low_result.score_band, "low")
        self.assertEqual(low_result.signals_passed, 4)
        self.assertEqual(low_result.signals_completed, 4)
        self.assertEqual(low_result.signals_skipped, 2)

    def test_unverified_score_band(self) -> None:
        result = self.engine.score(
            {
                "ocr": {"completed": False, "confidence": 0.0, "passed": False},
                "face_match": {"completed": False, "similarity": 0.0, "passed": False},
                "mpesa": {
                    "completed": True,
                    "name_match": False,
                    "phone_match": False,
                    "both_match": False,
                },
                "otp": {"completed": True, "verified": False},
                "device_fingerprint": {
                    "completed": True,
                    "is_trusted": False,
                    "risk_flags": ["bot_user_agent"],
                },
                "profile": {
                    "completed": True,
                    "has_name": True,
                    "has_phone": False,
                    "has_email": False,
                },
            }
        )

        self.assertEqual(result.total_score, 3)
        self.assertEqual(result.score_band, "unverified")
        self.assertEqual(result.signal_breakdown["profile"], 3)
        self.assertEqual(result.signals_passed, 1)
        self.assertEqual(result.signals_completed, 4)
        self.assertEqual(result.signals_skipped, 2)
        self.assertEqual(result.improvement_possible, 97)
        self.assertEqual(result.pdf_unlock_code, "")

    def test_ocr_can_score_when_provider_omits_confidence(self) -> None:
        result = self.engine.score(
            {
                "ocr": {
                    "completed": True,
                    "confidence": 0.0,
                    "passed": True,
                    "id_number": "12345678",
                },
            }
        )

        self.assertEqual(result.signal_breakdown["ocr"], 20)
        self.assertEqual(result.pdf_unlock_code, "5678")


if __name__ == "__main__":
    unittest.main()
