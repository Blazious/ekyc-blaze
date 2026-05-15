from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


MODULE_DIR = Path(__file__).resolve().parent / "pdf-generator"
if str(MODULE_DIR) not in sys.path:
    sys.path.insert(0, str(MODULE_DIR))


def _load_module(module_name: str, file_name: str):
    spec = importlib.util.spec_from_file_location(module_name, MODULE_DIR / file_name)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load {module_name} from {file_name}.")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_schemas = _load_module("core_pdf_generator_schemas", "schemas.py")
_generator = _load_module("core_pdf_generator_generator", "generator.py")

KYCReportData = _schemas.KYCReportData
KYCReportGenerator = _generator.KYCReportGenerator

__all__ = ["KYCReportData", "KYCReportGenerator"]
