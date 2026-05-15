"""
Mindee API client wrapper for the Mindee V2 SDK.
"""
from __future__ import annotations

import os
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, Iterable, Optional

from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential

try:
    from mindee import ClientV2, InferenceParameters, InferenceResponse, PathInput
except ImportError:  # pragma: no cover - handled at runtime when deps are missing
    ClientV2 = None
    InferenceParameters = None
    InferenceResponse = None
    PathInput = None


class MindeeClient:
    """Thin wrapper around the Mindee Python V2 SDK."""

    METADATA_KEYS = {
        "field_type",
        "indent_level",
        "polygon",
        "polygons",
        "locations",
        "bounding_box",
        "page_id",
        "page_index",
    }

    MODEL_ID_ENV_MAP = {
        "passport": "MINDEE_MODEL_ID_PASSPORT",
        "driver_license": "MINDEE_MODEL_ID_DRIVER_LICENSE",
        "drivers_license": "MINDEE_MODEL_ID_DRIVER_LICENSE",
        "id_card": "MINDEE_MODEL_ID_ID_CARD",
        "identification_card": "MINDEE_MODEL_ID_ID_CARD",
        "invoice": "MINDEE_MODEL_ID_INVOICE",
        "receipt": "MINDEE_MODEL_ID_RECEIPT",
    }

    def __init__(self, api_key: str, config: Dict[str, Any], env_vars: Optional[Dict[str, str]] = None):
        if ClientV2 is None or InferenceParameters is None or InferenceResponse is None or PathInput is None:
            raise RuntimeError(
                "The 'mindee' package is not installed. Run 'pip install -r requirements.txt' first."
            )

        self.api_key = api_key
        self.config = config.get("mindee", {})
        self.env_vars = env_vars or dict(os.environ)
        self.timeout = self.config.get("api", {}).get("timeout", 60)
        self.max_retries = self.config.get("api", {}).get("max_retries", 3)
        self.models = self.config.get("models", {})
        self.document_types = self.config.get("document_types", {})
        self.client = ClientV2(api_key)

        logger.info("MindeeClient initialized with a V2 API key")

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    def parse_document(self, file_path: str, doc_type: Optional[str] = None) -> Dict[str, Any]:
        """
        Parse a document using the appropriate Mindee product.
        """
        resolved_path = Path(file_path)
        if not resolved_path.exists():
            raise FileNotFoundError(f"Document not found: {resolved_path}")

        normalized_type = self._normalize_doc_type(doc_type)
        model_id = self._get_model_id(normalized_type)
        if not model_id:
            env_name = self._get_model_id_env_name(normalized_type)
            raise ValueError(
                f"No model ID configured for document type '{normalized_type}'. "
                f"Set {env_name} in your environment or .env file."
            )

        logger.info("Parsing {} with Mindee model {} ({})", resolved_path.name, normalized_type, model_id)

        input_doc = PathInput(str(resolved_path))
        params = InferenceParameters(
            model_id=model_id,
            rag=None,
            raw_text=None,
            polygon=None,
            confidence=None,
        )
        result = self.client.enqueue_and_get_result(
            InferenceResponse,
            input_doc,
            params,
        )

        parsed_data = self._format_response(result, normalized_type, model_id)
        logger.info("Successfully parsed {}", resolved_path.name)
        return parsed_data

    def _normalize_doc_type(self, doc_type: Optional[str]) -> str:
        if not doc_type:
            return "passport"
        normalized = doc_type.strip().lower()
        aliases = {
            "drivers_license": "driver_license",
            "identification_card": "id_card",
            "auto_detect": "passport",
        }
        return aliases.get(normalized, normalized)

    def _get_model_id_env_name(self, doc_type: str) -> str:
        doc_config = self.document_types.get(doc_type, {})
        return doc_config.get("model_id_env") or self.MODEL_ID_ENV_MAP.get(doc_type, "MINDEE_MODEL_ID_PASSPORT")

    def _get_model_id(self, doc_type: str) -> Optional[str]:
        env_name = self._get_model_id_env_name(doc_type)
        return self.env_vars.get(env_name) or os.environ.get(env_name)

    def _format_response(self, response: Any, doc_type: str, model_id: str) -> Dict[str, Any]:
        try:
            inference = getattr(response, "inference", None)
            result = getattr(inference, "result", None)
            fields = self._extract_result_fields(result)
            confidence = self._calculate_confidence(fields)
            ocr_text = self._extract_ocr_text(result)
            detected_type = self._extract_model_name(inference, doc_type, model_id)

            return {
                "success": True,
                "document_type": detected_type,
                "model_id": model_id,
                "fields": fields,
                "confidence": confidence,
                "ocr_text": ocr_text,
                "raw_response": str(inference) if inference is not None else str(response),
            }
        except Exception as exc:  # pragma: no cover - defensive formatting
            logger.exception("Error formatting Mindee response")
            return {
                "success": False,
                "error": str(exc),
                "document_type": doc_type,
                "model_id": model_id,
                "fields": {},
                "confidence": 0.0,
                "ocr_text": "",
            }

    def _extract_result_fields(self, result: Any) -> Dict[str, Any]:
        field_map = getattr(result, "fields", None)
        if field_map is None:
            return {}

        fields: Dict[str, Any] = {}
        for field_name, field_value in field_map.items():
            serialized = self._to_plain_data(field_value)
            if self._is_meaningful(serialized):
                fields[field_name] = serialized
        return fields

    def _extract_model_name(self, inference: Any, doc_type: str, model_id: str) -> Optional[str]:
        if inference is None:
            return self._get_document_label(doc_type)

        model = getattr(inference, "model", None)
        if model is not None:
            for attr_name in ("name", "id"):
                value = getattr(model, attr_name, None)
                if isinstance(value, str) and value and not self._looks_like_model_id(value, model_id):
                    return value

        for attr_name in ("name", "id"):
            value = getattr(inference, attr_name, None)
            if isinstance(value, str) and value and not self._looks_like_model_id(value, model_id):
                return value

        return self._get_document_label(doc_type)

    def _looks_like_model_id(self, value: str, model_id: str) -> bool:
        normalized = value.strip().lower()
        if normalized == model_id.strip().lower():
            return True
        if len(normalized) == 36 and normalized.count("-") == 4:
            return True
        return False

    def _get_document_label(self, doc_type: str) -> str:
        model_config = self.models.get(doc_type, {})
        if isinstance(model_config, dict):
            label = model_config.get("label")
            if isinstance(label, str) and label.strip():
                return label.strip()
        return doc_type.replace("_", " ").title()

    def _calculate_confidence(self, fields: Dict[str, Any]) -> float:
        confidences = []
        for field_value in fields.values():
            confidence = self._extract_numeric_confidence(field_value)
            if confidence is not None:
                confidences.append(confidence)

        if confidences:
            return round(sum(confidences) / len(confidences), 4)
        return 0.0

    def _extract_numeric_confidence(self, value: Any) -> Optional[float]:
        if isinstance(value, dict):
            confidence_value = value.get("confidence")
            mapped = self._normalize_confidence_value(confidence_value)
            if mapped is not None:
                return mapped
            for nested in value.values():
                candidate = self._extract_numeric_confidence(nested)
                if candidate is not None:
                    return candidate

        for attr_name in ("confidence", "probability"):
            candidate = getattr(value, attr_name, None)
            mapped = self._normalize_confidence_value(candidate)
            if mapped is not None:
                return mapped

        if isinstance(value, (list, tuple, set)):
            for nested in value:
                candidate = self._extract_numeric_confidence(nested)
                if candidate is not None:
                    return candidate

        return None

    def _normalize_confidence_value(self, value: Any) -> Optional[float]:
        if isinstance(value, (int, float)):
            return float(value)
        if value is None:
            return None

        normalized = str(value).strip().lower()
        mapping = {
            "certain": 1.0,
            "high": 0.85,
            "medium": 0.6,
            "low": 0.35,
        }
        return mapping.get(normalized)

    def _extract_ocr_text(self, result: Any) -> str:
        raw_text = getattr(result, "raw_text", None)
        if raw_text is None:
            return ""
        return str(raw_text)

    def _to_plain_data(self, value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, (str, int, float, bool)):
            return value
        if isinstance(value, (datetime, date)):
            return value.isoformat()
        if isinstance(value, Path):
            return str(value)
        if isinstance(value, dict):
            cleaned_dict = {
                str(key): self._to_plain_data(item)
                for key, item in value.items()
                if str(key) not in self.METADATA_KEYS
                if self._is_meaningful(self._to_plain_data(item))
            }
            return cleaned_dict or None
        if isinstance(value, (list, tuple, set)):
            items = [self._to_plain_data(item) for item in value]
            cleaned_items = [item for item in items if self._is_meaningful(item)]
            return cleaned_items or None

        fields = getattr(value, "fields", None)
        if isinstance(fields, dict):
            data = {
                str(key): self._to_plain_data(item)
                for key, item in fields.items()
                if str(key) not in self.METADATA_KEYS
                if self._is_meaningful(self._to_plain_data(item))
            }
            confidence = self._normalize_confidence_value(getattr(value, "confidence", None))
            locations = self._to_plain_data(getattr(value, "locations", None))
            if confidence is not None:
                data["confidence"] = confidence
            if self._is_meaningful(locations):
                data["locations"] = locations
            return data or None

        items = getattr(value, "items", None)
        if isinstance(items, list):
            serialized_items = [self._to_plain_data(item) for item in items]
            cleaned_items = [item for item in serialized_items if self._is_meaningful(item)]
            return cleaned_items or None

        for attr_name in ("value", "amount", "raw_value", "content"):
            candidate = getattr(value, attr_name, None)
            if candidate not in (None, ""):
                base_value = self._to_plain_data(candidate)
                confidence = self._normalize_confidence_value(getattr(value, "confidence", None))
                locations = self._to_plain_data(getattr(value, "locations", None))
                if confidence is None and not self._is_meaningful(locations):
                    return base_value
                wrapped = {"value": base_value}
                if confidence is not None:
                    wrapped["confidence"] = confidence
                if self._is_meaningful(locations):
                    wrapped["locations"] = locations
                return wrapped

        if hasattr(value, "__dict__"):
            data = {}
            for key, item in vars(value).items():
                clean_key = key.lstrip("_")
                if clean_key in self.METADATA_KEYS:
                    continue
                plain_item = self._to_plain_data(item)
                if self._is_meaningful(plain_item):
                    data[clean_key] = plain_item
            if data:
                return data

        return None

    def _is_meaningful(self, value: Any) -> bool:
        if value is None:
            return False
        if isinstance(value, str):
            return bool(value.strip())
        if isinstance(value, dict):
            return any(self._is_meaningful(item) for item in value.values())
        if isinstance(value, Iterable) and not isinstance(value, (str, bytes, dict)):
            return any(self._is_meaningful(item) for item in value)
        return True

    def parse_passport(self, file_path: str) -> Dict[str, Any]:
        return self.parse_document(file_path, doc_type="passport")

    def parse_driver_license(self, file_path: str) -> Dict[str, Any]:
        return self.parse_document(file_path, doc_type="driver_license")

    def parse_id_card(self, file_path: str) -> Dict[str, Any]:
        return self.parse_document(file_path, doc_type="id_card")
