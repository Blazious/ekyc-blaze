from __future__ import annotations

import base64
import html
import os
from pathlib import Path
from string import Template

from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import (
    Attachment,
    Disposition,
    FileContent,
    FileName,
    FileType,
    From,
    HtmlContent,
    Mail,
    To,
)

import smtplib
from email.message import EmailMessage

from core.mailer.schemas import KYCEmailPayload


SUMMARY_BY_BAND = {
    "verified": "Your identity has been successfully verified.",
    "partial": "Your identity verification is partially complete.",
    "low": "Your identity verification requires further review.",
    "unverified": "We were unable to verify your identity at this time.",
}

class KYCMailer:
    def __init__(self, system_name: str = "KYC Verification System") -> None:
        self.system_name = system_name
        self.template_path = Path(__file__).resolve().parent / "templates" / "results_email.html"

    def send_results(self, payload: KYCEmailPayload) -> bool:
        subject = f"Your KYC Verification Results - {payload.kyc_reference}"
        html_body = self._render_html(payload)
        from_email = os.getenv("FROM_EMAIL", "no-reply@kyc.local")
        from_name = os.getenv("FROM_NAME", self.system_name)

        # 1. ALWAYS save the PDF locally for safety and manual access
        reports_dir = Path(__file__).resolve().parents[2] / "scratch" / "reports"
        reports_dir.mkdir(parents=True, exist_ok=True)
        report_path = reports_dir / payload.pdf_filename
        report_path.write_bytes(payload.pdf_bytes)
        print(f"Saved PDF Report generated at: {report_path}")

        api_key = os.getenv("SENDGRID_API_KEY")
        smtp_server = os.getenv("SMTP_SERVER")

        if api_key:
            return self._send_sendgrid(payload, subject, html_body, from_email, from_name, api_key)
        elif smtp_server:
            return self._send_smtp(payload, subject, html_body, from_email, from_name, smtp_server)
        else:
            self._print_to_console(payload, subject, html_body)
            return False

    def _send_smtp(self, payload: KYCEmailPayload, subject: str, html_body: str, from_email: str, from_name: str, smtp_server: str) -> bool:
        port = int(os.getenv("SMTP_PORT", "587"))
        user = os.getenv("SMTP_USER", "")
        password = os.getenv("SMTP_PASSWORD", "")

        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = f"{from_name} <{from_email}>"
        msg["To"] = payload.to_email
        msg.add_alternative(html_body, subtype="html")
        msg.add_attachment(
            payload.pdf_bytes,
            maintype="application",
            subtype="pdf",
            filename=payload.pdf_filename,
        )

        try:
            with smtplib.SMTP(smtp_server, port) as server:
                server.starttls()
                if user and password:
                    server.login(user, password)
                server.send_message(msg)
            print(f"SMTP email sent successfully to {payload.to_email}")
            return True
        except Exception as exc:
            print(f"Failed to send KYC results via SMTP: {exc}")
            return False

    def _send_sendgrid(self, payload: KYCEmailPayload, subject: str, html_body: str, from_email: str, from_name: str, api_key: str) -> bool:
        message = Mail(
            from_email=From(from_email, from_name),
            to_emails=To(payload.to_email, payload.to_name),
            subject=subject,
            html_content=HtmlContent(html_body),
        )
        message.attachment = self._build_attachment(payload)

        try:
            client = SendGridAPIClient(api_key)
            response = client.send(message)
            if 200 <= response.status_code < 300:
                print(f"SendGrid email sent successfully to {payload.to_email}")
                return True
            print(f"SendGrid returned unsuccessful: {response.status_code}")
            return False
        except Exception as exc:
            print(f"Failed to send KYC results via SendGrid: {exc}")
            return False

    def _render_html(self, payload: KYCEmailPayload) -> str:
        template = Template(self.template_path.read_text(encoding="utf-8"))
        score_band = payload.score_band.lower()
        summary = SUMMARY_BY_BAND.get(score_band, SUMMARY_BY_BAND["unverified"])

        return template.safe_substitute(
            to_name=html.escape(payload.to_name),
            summary_paragraph=html.escape(summary),
            kyc_reference=html.escape(payload.kyc_reference),
            system_name=html.escape(self.system_name),
        )

    @staticmethod
    def _build_attachment(payload: KYCEmailPayload) -> Attachment:
        encoded_pdf = base64.b64encode(payload.pdf_bytes).decode("utf-8")
        return Attachment(
            FileContent(encoded_pdf),
            FileName(payload.pdf_filename),
            FileType("application/pdf"),
            Disposition("attachment"),
        )

    def _print_to_console(self, payload: KYCEmailPayload, subject: str, html_body: str) -> None:
        print("[MAILER DEV MODE] SENDGRID_API_KEY is not set. Email was not sent.")
        print(f"To: {payload.to_name} <{payload.to_email}>")
        print(f"Subject: {subject}")
        print(f"Attachment: {payload.pdf_filename} ({len(payload.pdf_bytes)} bytes, application/pdf)")
        print("HTML Body:")
        print(html_body)
