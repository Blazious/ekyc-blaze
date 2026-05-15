from __future__ import annotations

import sys
import tempfile
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, UploadFile, status
from fastapi.concurrency import run_in_threadpool


REPO_ROOT = Path(__file__).resolve().parents[2]
DOC_OCR_DIR = REPO_ROOT / "doc_ocr"
if str(DOC_OCR_DIR) not in sys.path:
    sys.path.insert(0, str(DOC_OCR_DIR))

from src.data_cleaner import DataCleaner
from src.document_parser import DocumentParser
from src.mindee_client import MindeeClient
from src.utils import load_config, load_env


DocType = Literal["passport", "driver_license", "id_card", "invoice", "receipt"]


class OCRExtractionService:
    def __init__(self) -> None:
        config = load_config()
        env_vars = load_env()

        api_key = env_vars.get("MINDEE_V2_API_KEY") or env_vars.get("MINDEE_API_KEY")
        if not api_key or api_key in {"your_mindee_api_key_here", "your_mindee_v2_api_key_here"}:
            raise RuntimeError("Please set MINDEE_V2_API_KEY in doc_ocr/.env before running the OCR API.")

        self.parser = DocumentParser(
            mindee_client=MindeeClient(api_key=api_key, config=config, env_vars=env_vars)
        )
        self.cleaner = DataCleaner()

    def extract(self, *, filename: str, file_bytes: bytes, doc_type: str) -> dict[str, object]:
        suffix = Path(filename or "upload.bin").suffix or ".bin"
        temp_path: Path | None = None

        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as handle:
                handle.write(file_bytes)
                temp_path = Path(handle.name)

            result = self.parser.parse(str(temp_path), doc_type=doc_type)
            if not result.get("success", False):
                return {
                    "success": False,
                    "error": result.get("error", "Document extraction failed."),
                    "document_type": result.get("document_type", doc_type),
                    "source_file": filename,
                    "extracted_data": {},
                    "validation": {
                        "is_valid": False,
                        "issues": ["Document extraction failed."],
                        "validated_fields": {},
                    },
                    "confidence": float(result.get("confidence", 0.0) or 0.0),
                    "ocr_text": result.get("ocr_text", ""),
                    "processing_time": datetime.utcnow().isoformat(),
                    "using_mindee": True,
                    "raw_response": result.get("raw_response", ""),
                }

            cleaned_fields = self.cleaner.clean(result.get("fields", {}))
            validation = self.cleaner.validate(cleaned_fields)

            return {
                "success": True,
                "document_type": result.get("document_type", doc_type),
                "source_file": filename,
                "extracted_data": cleaned_fields,
                "validation": validation,
                "confidence": float(result.get("confidence", 0.0) or 0.0),
                "ocr_text": result.get("ocr_text", ""),
                "processing_time": datetime.utcnow().isoformat(),
                "using_mindee": True,
                "raw_response": result.get("raw_response", ""),
            }
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)


@lru_cache(maxsize=1)
def get_service() -> OCRExtractionService:
    return OCRExtractionService()


app = FastAPI(title="OCR Extraction API", version="1.0.0")


@app.get("/health")
async def health() -> dict[str, str]:
    get_service()
    return {"status": "ok"}


@app.post("/extract")
async def extract_document(
    file: UploadFile = File(...),
    doc_type: DocType = Form(...),
) -> dict[str, object]:
    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded document is empty.",
        )

    return await run_in_threadpool(
        get_service().extract,
        filename=file.filename or "document.bin",
        file_bytes=file_bytes,
        doc_type=doc_type,
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8001, reload=False)
