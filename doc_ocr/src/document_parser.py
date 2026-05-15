"""
Main document parser using the Mindee API client.
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional

from loguru import logger

from src.mindee_client import MindeeClient


class DocumentParser:
    """Application-facing parser wrapper around the Mindee client."""

    def __init__(self, mindee_client: MindeeClient):
        self.mindee_client = mindee_client
        logger.info("DocumentParser initialized")

    def parse(self, file_path: str, doc_type: Optional[str] = None) -> Dict[str, object]:
        path = Path(file_path)
        if not path.exists():
            return {
                "success": False,
                "error": f"File not found: {path}",
                "document_type": "unknown",
                "fields": {},
            }

        selected_type = doc_type or self._auto_detect_type(path)

        try:
            result = self.mindee_client.parse_document(str(path), doc_type=selected_type)
            if result.get("success"):
                logger.info("Successfully parsed {} as {}", path.name, selected_type)
                return result
            return {
                "success": False,
                "error": result.get("error", "Unknown parsing error"),
                "document_type": selected_type,
                "fields": {},
            }
        except Exception as exc:
            logger.error("Document parsing failed for {}: {}", path.name, exc)
            return {
                "success": False,
                "error": str(exc),
                "document_type": selected_type,
                "fields": {},
            }

    def _auto_detect_type(self, file_path: Path) -> str:
        """Very lightweight heuristic fallback when no type is supplied."""
        filename = file_path.name.lower()
        if "passport" in filename:
            return "passport"
        if "license" in filename or "licence" in filename:
            return "driver_license"
        if "invoice" in filename:
            return "invoice"
        if "receipt" in filename:
            return "receipt"
        if "id" in filename or "identity" in filename:
            return "id_card"
        return "passport"

