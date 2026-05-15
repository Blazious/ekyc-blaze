from __future__ import annotations

from pydantic.dataclasses import dataclass


@dataclass(frozen=True)
class ScoringResult:
    total_score: int
    score_band: str
    signal_breakdown: dict[str, int]
    signals_passed: int
    signals_completed: int
    signals_skipped: int
    improvement_possible: int
    pdf_unlock_code: str
    pdf_unlock_scheme: str
