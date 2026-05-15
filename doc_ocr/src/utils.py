"""
Shared utility helpers for configuration, environment loading, logging, and I/O.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

import yaml
from dotenv import load_dotenv
from loguru import logger


BASE_DIR = Path(__file__).resolve().parent.parent


def load_config(config_path: str | Path | None = None) -> Dict[str, Any]:
    """Load YAML configuration from disk."""
    path = Path(config_path) if config_path else BASE_DIR / "config" / "config.yaml"
    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {path}")

    with path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def load_env(env_path: str | Path | None = None) -> Dict[str, str]:
    """Load environment variables from a .env file and return a copy of os.environ."""
    path = Path(env_path) if env_path else BASE_DIR / ".env"
    if path.exists():
        load_dotenv(path, override=True)
    return dict(os.environ)


def setup_logger(config: Dict[str, Any]) -> None:
    """Configure Loguru sinks for console and file output."""
    logging_config = config.get("logging", {})
    log_level = logging_config.get("level", "INFO")
    log_format = logging_config.get("format", "{time} | {level} | {message}")
    rotation = logging_config.get("rotation", "100 MB")
    retention = logging_config.get("retention", "7 days")

    log_dir = BASE_DIR / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    logger.remove()
    logger.add(sys.stderr, level=log_level, format=log_format)
    logger.add(
        log_dir / "app.log",
        level=log_level,
        format=log_format,
        rotation=rotation,
        retention=retention,
        enqueue=True,
    )


def create_directories() -> None:
    """Create runtime directories used by the app."""
    directories = [
        BASE_DIR / "data",
        BASE_DIR / "data" / "input",
        BASE_DIR / "data" / "output",
        BASE_DIR / "logs",
    ]
    for directory in directories:
        directory.mkdir(parents=True, exist_ok=True)


def save_json(data: Dict[str, Any], output_path: str | Path) -> None:
    """Persist JSON data to disk."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False, default=str)


def get_timestamp(config: Dict[str, Any] | None = None) -> str:
    """Return a formatted timestamp for filenames."""
    fmt = "%Y%m%d_%H%M%S"
    if config:
        fmt = config.get("output", {}).get("timestamp_format", fmt)
    return datetime.now().strftime(fmt)
