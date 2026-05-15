from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from schemas import DeviceSignals


BOT_USER_AGENT_TOKENS = ("headlesschrome", "phantomjs", "selenium")
EMULATOR_TOKENS = ("emulator", "simulator", "genymotion", "sdk_gphone", "bluestacks", "nox")
MOBILE_TOKENS = ("android", "iphone", "ipad", "mobile", "ios")

FLAG_WEIGHTS = {
    "suspicious_hardware_concurrency": 0.15,
    "missing_canvas_hash": 0.15,
    "missing_webgl_hash": 0.15,
    "suspicious_screen_size": 0.10,
    "bot_user_agent": 0.50,
    "shared_device": 0.30,
    "emulator_detected": 0.45,
}


@dataclass(frozen=True)
class DeviceEvaluation:
    fingerprint_hash: str
    is_trusted: bool
    risk_flags: list[str]
    confidence: float
    device_type: str


def normalize_signals(signals: DeviceSignals) -> dict[str, object]:
    return {
        "canvas_hash": (signals.canvas_hash or "").strip().lower(),
        "color_depth": int(signals.color_depth),
        "fonts_hash": (signals.fonts_hash or "").strip().lower(),
        "hardware_concurrency": int(signals.hardware_concurrency),
        "language": signals.language.strip().lower(),
        "platform": signals.platform.strip().lower(),
        "screen_height": int(signals.screen_height),
        "screen_width": int(signals.screen_width),
        "timezone": signals.timezone.strip(),
        "touch_support": bool(signals.touch_support),
        "user_agent": signals.user_agent.strip(),
        "webgl_hash": (signals.webgl_hash or "").strip().lower(),
    }


def generate_fingerprint_hash(signals: DeviceSignals) -> str:
    normalized = normalize_signals(signals)
    payload = json.dumps(normalized, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def infer_device_type(signals: DeviceSignals, risk_flags: list[str]) -> str:
    ua = signals.user_agent.lower()
    platform = signals.platform.lower()

    if "bot_user_agent" in risk_flags:
        return "bot"
    if "emulator_detected" in risk_flags:
        return "emulator"
    if any(token in ua or token in platform for token in MOBILE_TOKENS):
        return "mobile"
    if signals.touch_support and signals.screen_width <= 1024:
        return "mobile"
    return "desktop"


def evaluate_signals(signals: DeviceSignals, shared_device: bool) -> DeviceEvaluation:
    risk_flags: list[str] = []
    ua = signals.user_agent.lower()
    platform = signals.platform.lower()

    if signals.hardware_concurrency == 0 or signals.hardware_concurrency > 32:
        risk_flags.append("suspicious_hardware_concurrency")
    if not (signals.canvas_hash or "").strip():
        risk_flags.append("missing_canvas_hash")
    if not (signals.webgl_hash or "").strip():
        risk_flags.append("missing_webgl_hash")
    if signals.screen_width < 200 or signals.screen_height < 200:
        risk_flags.append("suspicious_screen_size")
    if any(token in ua for token in BOT_USER_AGENT_TOKENS):
        risk_flags.append("bot_user_agent")
    if any(token in ua or token in platform for token in EMULATOR_TOKENS):
        risk_flags.append("emulator_detected")
    if shared_device:
        risk_flags.append("shared_device")

    fingerprint_hash = generate_fingerprint_hash(signals)
    confidence = 1.0
    for flag in risk_flags:
        confidence -= FLAG_WEIGHTS.get(flag, 0.1)
    confidence = max(0.0, round(confidence, 4))

    device_type = infer_device_type(signals, risk_flags)
    is_trusted = (
        confidence >= 0.7
        and "shared_device" not in risk_flags
        and "bot_user_agent" not in risk_flags
        and "emulator_detected" not in risk_flags
    )

    return DeviceEvaluation(
        fingerprint_hash=fingerprint_hash,
        is_trusted=is_trusted,
        risk_flags=risk_flags,
        confidence=confidence,
        device_type=device_type,
    )
