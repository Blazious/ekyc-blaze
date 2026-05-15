from __future__ import annotations

import io

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from schemas import KYCReportData, SignalReportEntry


MAX_SIGNAL_POINTS = {
    "ocr": 25,
    "face_match": 20,
    "mpesa": 20,
    "otp": 15,
    "device": 10,
    "profile": 10,
}

SIGNAL_LABELS = {
    "ocr": "OCR",
    "face_match": "Face Match",
    "mpesa": "M-Pesa",
    "otp": "OTP",
    "device": "Device",
    "profile": "Profile",
}

STATUS_SYMBOLS = {
    "passed": "PASS",
    "failed": "FAIL",
    "skipped": "SKIP",
}

STATUS_COLORS = {
    "passed": colors.HexColor("#1b7f3a"),
    "failed": colors.HexColor("#b42318"),
    "skipped": colors.HexColor("#667085"),
}

BAND_COLORS = {
    "verified": colors.HexColor("#1b7f3a"),
    "partial": colors.HexColor("#b54708"),
    "low": colors.HexColor("#b54708"),
    "unverified": colors.HexColor("#b42318"),
}


class KYCReportGenerator:
    def __init__(self, system_name: str = "KYC Verification System") -> None:
        self.system_name = system_name

    def generate(self, report_data: KYCReportData) -> bytes:
        return self._build_pdf(report_data)

    def _build_pdf(self, report_data: KYCReportData) -> bytes:
        buffer = io.BytesIO()
        document = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            leftMargin=16 * mm,
            rightMargin=16 * mm,
            topMargin=14 * mm,
            bottomMargin=14 * mm,
        )

        styles = self._build_styles()
        story = []

        generated_at = report_data.completed_at.strftime("%Y-%m-%d %H:%M:%S")
        story.append(Paragraph("KYC VERIFICATION REPORT", styles["title"]))
        story.append(Spacer(1, 4))
        story.append(Paragraph(f"<b>KYC Reference:</b> {report_data.kyc_reference}", styles["meta"]))
        story.append(Paragraph(f"<b>Generated:</b> {generated_at}", styles["meta"]))
        story.append(Spacer(1, 10))

        story.append(Paragraph("Section 1 - Identity Summary", styles["section"]))
        band_label = report_data.score_band.upper()
        band_color = self._to_hex(BAND_COLORS.get(report_data.score_band.lower(), colors.black))
        identity_rows = [
            [Paragraph("<b>Full name</b>", styles["label"]), Paragraph(report_data.user_full_name, styles["body"])],
            [Paragraph("<b>Email</b>", styles["label"]), Paragraph(report_data.user_email, styles["body"])],
            [
                Paragraph("<b>Overall Score</b>", styles["label"]),
                Paragraph(f"{report_data.total_score}/100", styles["body"]),
            ],
            [
                Paragraph("<b>Band</b>", styles["label"]),
                Paragraph(f'<font color="{band_color}"><b>{band_label}</b></font>', styles["body"]),
            ],
        ]
        story.append(self._styled_table(identity_rows, [55 * mm, 115 * mm]))
        story.append(Spacer(1, 8))

        story.append(Paragraph("Section 2 - Verification Signal Results", styles["section"]))
        signal_rows = [
            [
                Paragraph("<b>Signal</b>", styles["table_header"]),
                Paragraph("<b>Result</b>", styles["table_header"]),
                Paragraph("<b>Points Awarded</b>", styles["table_header"]),
                Paragraph("<b>Notes</b>", styles["table_header"]),
            ]
        ]
        for signal_key in ("ocr", "face_match", "mpesa", "otp", "device", "profile"):
            entry = getattr(report_data.signals, signal_key)
            signal_rows.append(self._signal_row(signal_key, entry, styles))

        signal_table = Table(signal_rows, colWidths=[30 * mm, 25 * mm, 30 * mm, 95 * mm], repeatRows=1)
        signal_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e4e7ec")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#101828")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#d0d5dd")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(signal_table)
        story.append(Spacer(1, 8))

        story.append(Paragraph("Section 3 - Document Details", styles["section"]))
        ocr_rows = [
            [Paragraph("<b>Name on document</b>", styles["label"]), Paragraph(report_data.ocr_extracted.full_name or "-", styles["body"])],
            [Paragraph("<b>ID number</b>", styles["label"]), Paragraph(report_data.ocr_extracted.id_number or "-", styles["body"])],
            [Paragraph("<b>DOB</b>", styles["label"]), Paragraph(report_data.ocr_extracted.date_of_birth or "-", styles["body"])],
            [
                Paragraph("<b>Issuing district</b>", styles["label"]),
                Paragraph(report_data.ocr_extracted.issuing_district or "-", styles["body"]),
            ],
        ]
        story.append(self._styled_table(ocr_rows, [55 * mm, 115 * mm]))
        story.append(Spacer(1, 8))

        if report_data.score_band.lower() != "verified":
            story.append(Paragraph("Section 4 - How to Improve Your Score", styles["section"]))
            improvements = self._improvement_lines(report_data)
            for line in improvements:
                story.append(Paragraph(f"&bull; {line}", styles["bullet"]))
            story.append(Spacer(1, 8))

        story.append(Spacer(1, 6))
        story.append(
            Paragraph(
                f"This report was generated automatically by {self.system_name}.",
                styles["footer"],
            )
        )
        story.append(Paragraph(f"Reference: {report_data.kyc_reference}", styles["footer"]))

        document.build(story)
        return buffer.getvalue()

    def _build_styles(self):
        styles = getSampleStyleSheet()
        styles.add(
            ParagraphStyle(
                name="KycTitle",
                parent=styles["Heading1"],
                fontName="Helvetica-Bold",
                fontSize=18,
                leading=22,
                textColor=colors.HexColor("#101828"),
                spaceAfter=2,
            )
        )
        styles.add(
            ParagraphStyle(
                name="KycMeta",
                parent=styles["BodyText"],
                fontName="Helvetica",
                fontSize=9,
                leading=11,
                textColor=colors.HexColor("#475467"),
            )
        )
        styles.add(
            ParagraphStyle(
                name="KycSection",
                parent=styles["Heading2"],
                fontName="Helvetica-Bold",
                fontSize=11,
                leading=14,
                textColor=colors.HexColor("#101828"),
                spaceAfter=4,
                spaceBefore=2,
            )
        )
        styles.add(
            ParagraphStyle(
                name="KycLabel",
                parent=styles["BodyText"],
                fontName="Helvetica-Bold",
                fontSize=9,
                leading=11,
                textColor=colors.HexColor("#101828"),
            )
        )
        styles.add(
            ParagraphStyle(
                name="KycBody",
                parent=styles["BodyText"],
                fontName="Helvetica",
                fontSize=9,
                leading=11,
                textColor=colors.HexColor("#101828"),
            )
        )
        styles.add(
            ParagraphStyle(
                name="KycTableHeader",
                parent=styles["BodyText"],
                fontName="Helvetica-Bold",
                fontSize=8.5,
                leading=10,
                textColor=colors.HexColor("#101828"),
                alignment=TA_LEFT,
            )
        )
        styles.add(
            ParagraphStyle(
                name="KycFooter",
                parent=styles["BodyText"],
                fontName="Helvetica",
                fontSize=8,
                leading=10,
                textColor=colors.HexColor("#475467"),
            )
        )
        styles.add(
            ParagraphStyle(
                name="KycBullet",
                parent=styles["BodyText"],
                fontName="Helvetica",
                fontSize=9,
                leading=11,
                textColor=colors.HexColor("#101828"),
                leftIndent=8,
            )
        )

        return {
            "title": styles["KycTitle"],
            "meta": styles["KycMeta"],
            "section": styles["KycSection"],
            "label": styles["KycLabel"],
            "body": styles["KycBody"],
            "table_header": styles["KycTableHeader"],
            "footer": styles["KycFooter"],
            "bullet": styles["KycBullet"],
        }

    def _signal_row(self, signal_key: str, entry: SignalReportEntry, styles):
        status = entry.status.lower()
        status_symbol = STATUS_SYMBOLS.get(status, status.upper())
        status_color = self._to_hex(STATUS_COLORS.get(status, colors.black))

        return [
            Paragraph(SIGNAL_LABELS[signal_key], styles["body"]),
            Paragraph(f'<font color="{status_color}"><b>{status_symbol}</b></font>', styles["body"]),
            Paragraph(str(entry.score_awarded), styles["body"]),
            Paragraph(entry.details, styles["body"]),
        ]

    def _styled_table(self, rows, col_widths):
        table = Table(rows, colWidths=col_widths)
        table.setStyle(
            TableStyle(
                [
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#d0d5dd")),
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f8f9fc")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        return table

    def _improvement_lines(self, report_data: KYCReportData) -> list[str]:
        improvements: list[str] = []

        for signal_key in ("ocr", "face_match", "mpesa", "otp", "device", "profile"):
            entry = getattr(report_data.signals, signal_key)
            if entry.status.lower() == "skipped":
                improvements.append(
                    f"Complete {SIGNAL_LABELS[signal_key]} to unlock up to {MAX_SIGNAL_POINTS[signal_key]} more points."
                )

        if not improvements:
            improvements.append("No signals were skipped. Focus on improving the failed verification checks.")

        return improvements

    @staticmethod
    def _to_hex(color_value) -> str:
        red = int(round(color_value.red * 255))
        green = int(round(color_value.green * 255))
        blue = int(round(color_value.blue * 255))
        return f"#{red:02x}{green:02x}{blue:02x}"
