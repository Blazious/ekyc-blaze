from __future__ import annotations

import io
import re

import pdfplumber


PHONE_PATTERN = re.compile(r"(?:\+?254|0)\s*7(?:[\s-]*\d){8}")
PHONE_LABEL_PATTERN = re.compile(
    r"(?i)\b(?:msisdn|phone(?:\s+number)?|mobile(?:\s+number)?|tel(?:ephone)?)\b\s*[:\-]?\s*((?:\+?254|0)\s*7(?:[\s-]*\d){8})"
)
NAME_INLINE_PATTERNS = (
    re.compile(r"(?i)^account\s+name\s*[:\-]?\s*(.+)$"),
    re.compile(r"(?i)^customer\s+name\s*[:\-]?\s*(.+)$"),
    re.compile(r"(?i)^full\s+name\s*[:\-]?\s*(.+)$"),
    re.compile(r"(?i)^name\s*[:\-]?\s*(.+)$"),
)
NAME_ANYWHERE_PATTERN = re.compile(
    r"(?i)\b(?:account|customer|client|subscriber|full)?\s*name\b\s*[:\-]?\s*([A-Z][A-Za-z\.'-]+(?:\s+[A-Z][A-Za-z\.'-]+){1,5})"
)
NAME_ONLY_LABELS = {
    "account name",
    "account holder",
    "customer name",
    "full name",
    "client name",
    "subscriber name",
    "name",
}
HEADER_EXCLUSIONS = (
    "mpesa",
    "m-pesa",
    "statement",
    "transaction",
    "period",
    "page",
    "generated",
    "summary",
    "receipt",
    "ref",
    "reference",
    "opening balance",
    "closing balance",
)


def extract_pdf_text(pdf_bytes: bytes) -> tuple[str, str]:
    if not pdf_bytes:
        raise ValueError("Uploaded PDF is empty.")

    pages_text: list[str] = []
    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            if not pdf.pages:
                raise ValueError("Uploaded PDF has no pages.")

            for page in pdf.pages:
                pages_text.append(page.extract_text() or "")
    except Exception as exc:
        raise ValueError(f"Unsupported or corrupted PDF: {exc}") from exc

    full_text = "\n".join(pages_text).strip()
    if not full_text:
        raise ValueError("No text could be extracted from the PDF.")

    first_page_text = pages_text[0].strip()
    return full_text, first_page_text


def clean_line(line: str) -> str:
    line = re.sub(r"\s+", " ", line).strip()
    return line.strip(":-|")


def clean_name_candidate(candidate: str) -> str | None:
    candidate = clean_line(candidate)
    candidate = re.split(r"\s{2,}|\|", candidate)[0]
    candidate = re.sub(r"(?i)\b(?:statement|period|page|msisdn|phone(?: number)?)\b.*$", "", candidate)
    candidate = re.sub(r"\s+", " ", candidate).strip(" :-|")

    if not candidate:
        return None
    if len(candidate) < 5:
        return None
    if any(char.isdigit() for char in candidate):
        return None

    words = candidate.split()
    if len(words) < 2 or len(words) > 6:
        return None
    if not re.fullmatch(r"[A-Za-z][A-Za-z\s\.'-]*", candidate):
        return None

    return candidate


def extract_name_from_lines(lines: list[str]) -> str | None:
    for index, raw_line in enumerate(lines):
        line = clean_line(raw_line)
        if not line:
            continue

        for pattern in NAME_INLINE_PATTERNS:
            match = pattern.match(line)
            if match:
                candidate = clean_name_candidate(match.group(1))
                if candidate:
                    return candidate

        if line.lower() in NAME_ONLY_LABELS and index + 1 < len(lines):
            candidate = clean_name_candidate(lines[index + 1])
            if candidate:
                return candidate

    return None


def score_header_candidate(candidate: str) -> int:
    words = candidate.split()
    score = 0

    if 2 <= len(words) <= 4:
        score += 3
    if candidate == candidate.upper():
        score += 2
    if candidate == candidate.title():
        score += 1
    if len(candidate) <= 40:
        score += 1

    return score


def extract_name_from_header(first_page_text: str) -> str | None:
    lines = [clean_line(line) for line in first_page_text.splitlines() if clean_line(line)]
    header_lines = lines[:15]
    candidates: list[tuple[int, str]] = []

    for line in header_lines:
        lowered = line.lower()
        if any(term in lowered for term in HEADER_EXCLUSIONS):
            continue

        candidate = clean_name_candidate(line)
        if candidate:
            candidates.append((score_header_candidate(candidate), candidate))

    if not candidates:
        return None

    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]


def extract_name(full_text: str, first_page_text: str) -> str | None:
    first_page_lines = first_page_text.splitlines()
    full_text_lines = full_text.splitlines()

    for lines in (first_page_lines, full_text_lines):
        candidate = extract_name_from_lines(lines)
        if candidate:
            return candidate

    for text in (first_page_text, full_text):
        match = NAME_ANYWHERE_PATTERN.search(text)
        if match:
            candidate = clean_name_candidate(match.group(1))
            if candidate:
                return candidate

    return extract_name_from_header(first_page_text)


def extract_phone(full_text: str, first_page_text: str) -> str | None:
    for text in (first_page_text, full_text):
        labelled_match = PHONE_LABEL_PATTERN.search(text)
        if labelled_match:
            return clean_line(labelled_match.group(1))

    generic_match = PHONE_PATTERN.search(first_page_text) or PHONE_PATTERN.search(full_text)
    if generic_match:
        return clean_line(generic_match.group(0))

    return None


def parse_mpesa_statement(pdf_bytes: bytes) -> tuple[str | None, str | None]:
    full_text, first_page_text = extract_pdf_text(pdf_bytes)
    extracted_name = extract_name(full_text, first_page_text)
    extracted_phone = extract_phone(full_text, first_page_text)
    return extracted_name, extracted_phone
