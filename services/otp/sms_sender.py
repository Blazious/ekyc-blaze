from __future__ import annotations

import os
import re
import smtplib
from email.message import EmailMessage

from otp_generator import get_expiry_minutes

EMAIL_REGEX = re.compile(r"^[^\s@]+@([^\s@.,]+\.)+[^\s@.,]{2,}$")


def normalize_email(email: str) -> str:
    return email.strip().lower()


def build_otp_message(otp_code: str) -> str:
    expiry_minutes = get_expiry_minutes()
    return f"Your verification code is {otp_code}. It expires in {expiry_minutes} minutes."


def build_otp_html(otp_code: str) -> str:
    expiry_minutes = get_expiry_minutes()
    return f"""
    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; color: #0f172a;">
        <h2 style="margin-bottom: 12px;">Your OTP Verification Code</h2>
        <p style="margin-bottom: 16px;">Use the code below to complete your verification:</p>
        <div style="background-color: #f8fafc; border: 1px solid #cbd5e1; border-radius: 12px; padding: 20px; text-align: center; font-size: 32px; letter-spacing: 6px; font-weight: bold;">
            {otp_code}
        </div>
        <p style="color: #475569; font-size: 12px; margin-top: 20px;">
            This code expires in {expiry_minutes} minutes. If you did not request this, you can safely ignore this email.
        </p>
    </div>
    """.strip()


def _get_email_settings():
    host = os.getenv("EMAIL_HOST", "smtp.gmail.com")
    port = os.getenv("EMAIL_PORT", "587")
    user = os.getenv("EMAIL_USER")
    password = os.getenv("EMAIL_APP_PASSWORD")
    from_name = os.getenv("EMAIL_FROM_NAME", "KYC App")
    if not user or not password:
        return None, "Email SMTP credentials are not set."

    try:
        port_value = int(port)
    except ValueError:
        return None, "EMAIL_PORT must be a valid integer."

    return {
        "host": host,
        "port": port_value,
        "user": user,
        "password": password,
        "from_name": from_name,
    }, None


async def send_otp_email(email: str, otp_code: str) -> tuple[bool, str]:
    dev_mode = os.getenv("DEV_MODE", "false").lower() == "true"
    normalized_email = normalize_email(email)
    if not EMAIL_REGEX.match(normalized_email):
        return False, "A valid email address is required."

    if dev_mode:
        print(f"[OTP DEV MODE] Sending OTP {otp_code} to {normalized_email}")
        return True, "OTP generated and printed to console (DEV_MODE enabled)."

    settings, error = _get_email_settings()
    if settings is None:
        return False, error or "Email settings are unavailable."

    message = EmailMessage()
    message["From"] = f'"{settings["from_name"]}" <{settings["user"]}>'
    message["To"] = normalized_email
    message["Subject"] = "Your Verification Code"
    message.set_content(
        f"Your verification code is: {otp_code}\n\nThis code expires in {get_expiry_minutes()} minutes."
    )
    message.add_alternative(build_otp_html(otp_code), subtype="html")

    try:
        with smtplib.SMTP(settings["host"], settings["port"], timeout=20) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(settings["user"], settings["password"])
            server.send_message(message)
        return True, "OTP sent successfully by email."
    except Exception as e:
        return False, f"Email delivery failed: {str(e)}"
