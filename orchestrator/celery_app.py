from __future__ import annotations

import os
from pathlib import Path

from celery import Celery
from dotenv import load_dotenv


load_dotenv(Path(__file__).resolve().parent / ".env")


REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

celery_app = Celery(
    "orchestrator",
    broker=REDIS_URL,
    backend=REDIS_URL,
    include=["orchestrator.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
)
