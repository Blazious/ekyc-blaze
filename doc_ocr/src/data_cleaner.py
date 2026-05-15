"""
Data cleaning and validation for Mindee API output.
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, List, Optional

from loguru import logger


class DataCleaner:
    """Clean and validate extracted document fields."""

    PLACEHOLDER_KEYS = {
        "field_type",
        "indent_level",
        "polygon",
        "polygons",
        "locations",
        "bounding_box",
        "page_id",
        "page_index",
        "confidence",
    }

    def __init__(self):
        self.date_formats = ["%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%Y%m%d"]
        self.field_mapping = {
            "id_number": [
                "id_number",
                "identification_number",
                "national_id",
                "document_number",
                "passport_number",
                "passport_no",
                "number",
            ],
            "surname": ["surname", "surnames", "last_name", "family_name"],
            "given_names": ["given_names", "first_name", "given_name", "forename"],
            "date_of_birth": ["date_of_birth", "birth_date", "dob", "birthdate"],
            "date_of_expiry": ["date_of_expiry", "expiry_date", "expiration_date", "valid_until"],
            "nationality": ["nationality", "citizenship", "country"],
            "license_number": ["license_number", "drivers_license_number", "license_no"],
        }
        logger.info("DataCleaner initialized")

    def clean(self, data: Dict[str, Any]) -> Dict[str, Any]:
        cleaned: Dict[str, Any] = {}
        standardized = self._standardize_fields(data)

        for key, value in standardized.items():
            if value in (None, "", [], {}):
                continue
            cleaned_value = self._clean_field(key, value)
            if cleaned_value not in (None, "", [], {}):
                cleaned[key] = cleaned_value

        return cleaned

    def _standardize_fields(self, data: Dict[str, Any]) -> Dict[str, Any]:
        standardized: Dict[str, Any] = {}
        for current_key, value in data.items():
            current_key_lower = current_key.lower()
            standardized_key = None

            for std_key, variations in self.field_mapping.items():
                if current_key_lower == std_key or current_key_lower in variations:
                    standardized_key = std_key
                    break

            if standardized_key is None:
                standardized_key = re.sub(r"[^\w]", "_", current_key_lower).strip("_")

            standardized[standardized_key] = value
        return standardized

    def _clean_field(self, key: str, value: Any) -> Any:
        if isinstance(value, list):
            cleaned_items = [self._clean_field(key, item) for item in value]
            cleaned_items = [item for item in cleaned_items if item not in (None, "", [], {})]
            return cleaned_items or None

        if isinstance(value, dict):
            cleaned_dict = {}
            for nested_key, nested_value in value.items():
                if nested_key in self.PLACEHOLDER_KEYS:
                    continue
                cleaned_value = self._clean_field(nested_key, nested_value)
                if cleaned_value not in (None, "", [], {}):
                    cleaned_dict[nested_key] = cleaned_value
            if "value" in cleaned_dict and len(cleaned_dict) == 1:
                return cleaned_dict["value"]
            return cleaned_dict or None

        value_str = str(value).strip()
        if not value_str:
            return None

        key_lower = key.lower()
        if "date" in key_lower:
            return self._clean_date(value_str)
        if "name" in key_lower or key_lower in {"surname", "given_names"}:
            return self._clean_name(value_str)
        if "number" in key_lower or key_lower.endswith("_id") or key_lower == "id_number":
            return self._clean_id(value_str)
        if "email" in key_lower:
            return self._clean_email(value_str)
        if "phone" in key_lower:
            return self._clean_phone(value_str)
        if "nationality" in key_lower:
            return self._clean_nationality(value_str)

        return re.sub(r"[^\w\s\-\.]", "", value_str).strip()

    def _clean_date(self, date_str: str) -> Optional[str]:
        cleaned = re.sub(r"[^\d/\-]", "", date_str)
        for fmt in self.date_formats:
            try:
                date_obj = datetime.strptime(cleaned, fmt)
                return date_obj.strftime("%Y-%m-%d")
            except ValueError:
                continue

        logger.debug("Could not parse date: {}", date_str)
        return date_str

    def _clean_name(self, name: str) -> Optional[str]:
        cleaned = re.sub(r"[^\w\s\-]", "", name)
        cleaned = " ".join(cleaned.split())
        cleaned = " ".join(word.capitalize() for word in cleaned.split())
        return cleaned or None

    def _clean_id(self, id_str: str) -> Optional[str]:
        cleaned = re.sub(r"[^\w]", "", id_str).upper()
        return cleaned or None

    def _clean_email(self, email: str) -> Optional[str]:
        email = email.lower().strip()
        pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
        return email if re.match(pattern, email) else None

    def _clean_phone(self, phone: str) -> Optional[str]:
        cleaned = re.sub(r"[^\d+]", "", phone)
        return cleaned if len(re.sub(r"[^\d]", "", cleaned)) >= 8 else None

    def _clean_nationality(self, nationality: str) -> Optional[str]:
        cleaned = nationality.upper().strip()
        country_codes = {
            "USA": "US",
            "UNITED STATES": "US",
            "AMERICAN": "US",
            "GBR": "GB",
            "UNITED KINGDOM": "GB",
            "BRITISH": "GB",
            "CAN": "CA",
            "CANADA": "CA",
            "CANADIAN": "CA",
            "AUS": "AU",
            "AUSTRALIA": "AU",
            "AUSTRALIAN": "AU",
        }

        if cleaned in country_codes:
            return country_codes[cleaned]
        return cleaned or None

    def validate(self, data: Dict[str, Any]) -> Dict[str, Any]:
        validation = {
            "is_valid": True,
            "issues": [],
            "validated_fields": {},
        }

        required_fields = ["date_of_birth"]
        for field in required_fields:
            if field not in data or not data[field]:
                validation["is_valid"] = False
                validation["issues"].append(f"Missing required field: {field}")

        for field, value in data.items():
            validation["validated_fields"][field] = value
            if "date" in field and isinstance(value, str) and value:
                if not self._validate_date_format(value):
                    validation["is_valid"] = False
                    validation["issues"].append(f"Invalid date format in {field}: {value}")

        return validation

    def _validate_date_format(self, date_str: str) -> bool:
        formats: List[str] = self.date_formats + ["%Y-%m-%d"]
        for fmt in formats:
            try:
                datetime.strptime(date_str, fmt)
                return True
            except ValueError:
                continue
        return False
