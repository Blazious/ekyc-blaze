from __future__ import annotations

import re

from thefuzz import fuzz


NAME_MATCH_THRESHOLD = 0.80


def normalize_phone(phone: str | None) -> str | None:
    if not phone:
        return None

    digits = re.sub(r"\D", "", phone)
    if not digits:
        return None

    if digits.startswith("2547") and len(digits) == 12:
        return digits
    if digits.startswith("07") and len(digits) == 10:
        return f"254{digits[1:]}"
    if digits.startswith("7") and len(digits) == 9:
        return f"254{digits}"

    return None


def normalize_name(name: str | None) -> str:
    if not name:
        return ""

    normalized = re.sub(r"[^A-Za-z0-9\s]", " ", name.upper())
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return normalized


def compute_name_similarity(extracted_name: str | None, expected_name: str | None) -> float:
    extracted_normalized = normalize_name(extracted_name)
    expected_normalized = normalize_name(expected_name)
    if not extracted_normalized or not expected_normalized:
        return 0.0

    score = fuzz.token_set_ratio(extracted_normalized, expected_normalized)
    return round(score / 100.0, 4)


def compare_statement_details(
    extracted_name: str | None,
    extracted_phone: str | None,
    expected_name: str,
    expected_phone: str,
) -> dict[str, object]:
    normalized_extracted_phone = normalize_phone(extracted_phone)
    normalized_expected_phone = normalize_phone(expected_phone)
    name_similarity = compute_name_similarity(extracted_name, expected_name)

    name_match = name_similarity >= NAME_MATCH_THRESHOLD
    phone_match = (
        normalized_extracted_phone is not None
        and normalized_expected_phone is not None
        and normalized_extracted_phone == normalized_expected_phone
    )
    both_match = name_match and phone_match

    confidence = round((name_similarity + (1.0 if phone_match else 0.0)) / 2.0, 4)

    return {
        "extracted_name": extracted_name,
        "extracted_phone": normalized_extracted_phone,
        "name_match": name_match,
        "phone_match": phone_match,
        "name_similarity": name_similarity,
        "both_match": both_match,
        "confidence": confidence,
    }
