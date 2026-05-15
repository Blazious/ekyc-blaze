# KYC Document Extractor with Mindee API

Extract structured data from passports, driver's licenses, ID cards, invoices, and receipts using Mindee's V2 models and a Gradio UI.

## Features

- Single Mindee V2 API key for all supported models in your organization
- Mindee V2 SDK integration using per-model `model_id` values from your dashboard
- Gradio web interface for quick testing
- JSON export to `data/output/`
- Basic post-processing and validation for extracted fields

## Project Structure

```text
.
|-- config/
|   `-- config.yaml
|-- data/
|   |-- input/
|   `-- output/
|-- logs/
|-- src/
|   |-- data_cleaner.py
|   |-- document_parser.py
|   |-- mindee_client.py
|   `-- utils.py
|-- ui/
|   `-- gradio_app.py
|-- .env
|-- .env.example
|-- main.py
`-- requirements.txt
```

## Setup

1. Create and activate a virtual environment.
2. Install dependencies:

```bash
python -m pip install -U pip setuptools wheel
python -m pip install -r requirements.txt
```

3. Update `.env` with your real Mindee V2 API key and model IDs:

```env
MINDEE_V2_API_KEY=your_real_api_key_here
MINDEE_MODEL_ID_PASSPORT=your_passport_model_id
MINDEE_MODEL_ID_DRIVER_LICENSE=your_driver_license_model_id
MINDEE_MODEL_ID_ID_CARD=your_id_card_model_id
MINDEE_MODEL_ID_INVOICE=your_invoice_model_id
MINDEE_MODEL_ID_RECEIPT=your_receipt_model_id
```

4. Run the app:

```bash
python main.py
```

5. Open `http://localhost:7860`.

## Mindee Model Notes

This scaffold now uses the Mindee V2 flow:

- one V2 API key for your organization
- one `model_id` per document type
- polling via the V2 Python SDK

To find a model ID, open the model in the Mindee dashboard and copy it from Model Settings.

## Output Example

```json
{
  "document_type": "passport",
  "source_file": "sample-passport.jpg",
  "extracted_data": {
    "document_number": "AB1234567",
    "given_names": "John",
    "surname": "Smith",
    "date_of_birth": "1990-01-01",
    "nationality": "US"
  },
  "validation": {
    "is_valid": true,
    "issues": [],
    "validated_fields": {
      "document_number": "AB1234567",
      "given_names": "John",
      "surname": "Smith",
      "date_of_birth": "1990-01-01",
      "nationality": "US"
    }
  },
  "confidence": 0.95,
  "ocr_text": "",
  "processing_time": "2026-03-31T12:00:00",
  "using_mindee": true
}
```

## Notes

- As of 2026-03-31, the latest published Python package line for Mindee V2 is `mindee~=4.34`, and V2 requires a `model_id` per model.
- The requirements were trimmed to packages the scaffold actually imports, which avoids unnecessary `numpy`/OpenCV builds on Python 3.13.
- The scaffold is ready for local development, but you still need to install dependencies before running it.
- Some Mindee products return slightly different field shapes. The client includes a generic serializer so the UI can still display them without hard-coding every field.
