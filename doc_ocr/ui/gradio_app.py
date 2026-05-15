"""
Gradio UI for KYC Document Extractor with Mindee API.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import gradio as gr
from loguru import logger

from src.data_cleaner import DataCleaner
from src.document_parser import DocumentParser
from src.mindee_client import MindeeClient
from src.utils import create_directories, get_timestamp, load_config, load_env, save_json, setup_logger


class KYCApp:
    """Gradio application for KYC document extraction."""

    def __init__(self):
        self.config = load_config()
        self.env_vars = load_env()

        setup_logger(self.config)
        create_directories()

        api_key = self.env_vars.get("MINDEE_V2_API_KEY") or self.env_vars.get("MINDEE_API_KEY")
        if not api_key or api_key in {"your_mindee_api_key_here", "your_mindee_v2_api_key_here"}:
            logger.error("Mindee API key not configured")
            raise ValueError("Please set MINDEE_V2_API_KEY in .env before running the app.")

        self.mindee_client = MindeeClient(api_key=api_key, config=self.config, env_vars=self.env_vars)
        self.data_cleaner = DataCleaner()
        self.parser = DocumentParser(mindee_client=self.mindee_client)

        logger.info("KYCApp initialized successfully")

    def process_document(self, file_path: Optional[str], doc_type: str) -> Tuple[str, Optional[Dict[str, Any]]]:
        """
        Process an uploaded document and return a formatted summary plus raw JSON data.
        """
        if not file_path:
            return "Please upload a document first.", None

        try:
            result = self.parser.parse(file_path, doc_type=doc_type)
            if not result.get("success"):
                error_msg = f"Extraction failed: {result.get('error', 'Unknown error')}"
                return error_msg, None

            cleaned_fields = self.data_cleaner.clean(result.get("fields", {}))
            validation = self.data_cleaner.validate(cleaned_fields)

            output_data = {
                "document_type": result.get("document_type", doc_type),
                "source_file": Path(file_path).name,
                "extracted_data": cleaned_fields,
                "validation": validation,
                "confidence": result.get("confidence", 0.0),
                "ocr_text": result.get("ocr_text", ""),
                "processing_time": datetime.now().isoformat(),
                "using_mindee": True,
            }

            output_filename = f"kyc_extract_{get_timestamp(self.config)}.json"
            output_path = Path("data/output") / output_filename
            save_json(output_data, output_path)

            formatted_output = self._format_output(
                document_type=result.get("document_type", doc_type),
                fields=cleaned_fields,
                validation=validation,
                confidence=result.get("confidence", 0.0),
                saved_path=output_path,
            )
            return formatted_output, output_data
        except Exception as exc:
            logger.exception("Processing error")
            return f"Error processing document: {exc}", None

    def _format_output(
        self,
        document_type: str,
        fields: Dict[str, Any],
        validation: Dict[str, Any],
        confidence: float,
        saved_path: Path,
    ) -> str:
        lines = []
        confidence_text = f"{confidence:.2%}" if confidence > 0 else "N/A"
        lines.append("=" * 60)
        lines.append("KYC DOCUMENT EXTRACTION RESULTS")
        lines.append("=" * 60)
        lines.append(f"Document Type: {document_type}")
        lines.append(f"Confidence Score: {confidence_text}")
        lines.append(f"Validation Status: {'PASSED' if validation.get('is_valid') else 'FAILED'}")
        lines.append("")
        lines.append("EXTRACTED INFORMATION")
        lines.append("-" * 60)

        if fields:
            for key, value in fields.items():
                display_key = key.replace("_", " ").title()
                lines.append(f"{display_key}: {value}")
        else:
            lines.append("No fields were extracted.")

        if validation.get("issues"):
            lines.append("")
            lines.append("VALIDATION ISSUES")
            lines.append("-" * 60)
            for issue in validation["issues"]:
                lines.append(f"- {issue}")

        lines.append("")
        lines.append(f"Results saved to: {saved_path}")
        return "\n".join(lines)

    def create_interface(self) -> gr.Blocks:
        """Create the Gradio interface."""
        with gr.Blocks(title="KYC Document Extractor", theme=gr.themes.Soft()) as demo:
            gr.Markdown(
                """
                # KYC Document Extractor with Mindee AI
                Extract structured data from passports, driver's licenses, ID cards, invoices, and receipts.
                """
            )

            with gr.Row():
                with gr.Column(scale=1):
                    file_input = gr.File(
                        label="Upload Document",
                        file_types=[".jpg", ".jpeg", ".png", ".pdf"],
                        type="filepath",
                    )

                    doc_type = gr.Dropdown(
                        choices=[
                            "passport",
                            "driver_license",
                            "id_card",
                            "invoice",
                            "receipt",
                        ],
                        label="Document Type",
                        value="passport",
                    )

                    process_btn = gr.Button("Extract Data", variant="primary", size="lg")
                    clear_btn = gr.Button("Clear", variant="secondary")

                    gr.Markdown(
                        """
                        ### Instructions
                        1. Upload a clear image or PDF of the document.
                        2. Select the document type.
                        3. Click `Extract Data`.
                        4. Review the structured output and JSON payload.
                        """
                    )

                with gr.Column(scale=2):
                    output_text = gr.Textbox(
                        label="Extracted Information",
                        lines=22,
                        max_lines=28,
                        interactive=False,
                        placeholder="Results will appear here...",
                    )

                    with gr.Accordion("JSON Output", open=False):
                        json_output = gr.JSON(label="Raw JSON Data")

            process_btn.click(
                fn=self.process_document,
                inputs=[file_input, doc_type],
                outputs=[output_text, json_output],
            )

            clear_btn.click(
                fn=lambda: [None, "", None],
                outputs=[file_input, output_text, json_output],
            )

        return demo


def main() -> None:
    """Application entry point."""
    app = KYCApp()
    demo = app.create_interface()
    demo.queue()
    demo.launch(
        server_name="0.0.0.0",
        server_port=7860,
        share=False,
        debug=False,
    )


if __name__ == "__main__":
    main()
