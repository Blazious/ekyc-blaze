from __future__ import annotations

from pydantic import BaseModel


class DeviceSignals(BaseModel):
    user_agent: str
    screen_width: int
    screen_height: int
    color_depth: int
    timezone: str
    language: str
    platform: str
    hardware_concurrency: int
    touch_support: bool
    canvas_hash: str | None = None
    webgl_hash: str | None = None
    fonts_hash: str | None = None


class DeviceFingerprintRequest(BaseModel):
    user_id: str
    kyc_job_id: str
    signals: DeviceSignals


class DeviceFingerprintResponse(BaseModel):
    fingerprint_hash: str
    is_trusted: bool
    risk_flags: list[str]
    confidence: float
    device_type: str


class DeviceCheckResponse(BaseModel):
    has_fingerprint: bool
    is_trusted: bool
    fingerprint_count: int
    risk_flags: list[str]
