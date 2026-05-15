# KYC Verification Command Center

A local, multi-service KYC verification system for onboarding users, extracting identity document data, matching document photos with live selfies, checking supporting verification signals, scoring the result, and generating an accessible PDF report.

The project is organized as a small microservice stack with a Next.js frontend, Python FastAPI services, a shared SQLite database for local development, and separate processors for OCR, face matching, M-Pesa statement checks, OTP verification, device fingerprinting, PDF generation, and email delivery.

## What The System Does

The KYC workflow verifies a customer through these signals:

- User profile: name, email, and phone number captured during signup.
- Document OCR: extracts fields from an identity document using Mindee V2.
- Face and liveness: compares a document image with a live selfie using InsightFace.
- M-Pesa statement check: parses a statement PDF and compares extracted identity details.
- OTP verification: verifies the user through an OTP flow.
- Device trust: records browser/device signals and flags risky devices.
- Final scoring: combines the signals into a 0-100 KYC score and status band.
- PDF report: generates a downloadable PDF report after finalisation.

## Repository Layout

```text
.
|-- core/
|   |-- auth/                  # Authentication API
|   |-- database/              # SQLAlchemy models, DB setup, migrations
|   |-- mailer/                # Email/report delivery helpers
|   |-- pdf-generator/         # KYC PDF report generation
|   `-- scoring/               # Scoring engine and tests
|-- doc_ocr/                   # Mindee OCR service and OCR utilities
|-- face-matching-system/      # InsightFace face matching service
|-- frontend/                  # Next.js dashboard and KYC UI
|-- orchestrator/              # Main KYC API and workflow coordinator
|-- services/
|   |-- device-fingerprint/    # Device trust API
|   |-- mpesa-parser/          # M-Pesa PDF parser API
|   |-- ocr-api/               # Alternate OCR API wrapper
|   `-- otp/                   # OTP service
|-- scratch/                   # Logs, generated reports, temporary local output
|-- kyc.db                     # Local SQLite database
`-- start_all.ps1              # Starts the full local stack
```

## Service Ports

| Service | URL |
| --- | --- |
| Frontend | `http://localhost:3000` |
| Orchestrator | `http://localhost:8000` |
| OCR | `http://localhost:8001` |
| Face Match | `http://localhost:8002` |
| M-Pesa Parser | `http://localhost:8003` |
| OTP | `http://localhost:8004` |
| Device Fingerprint | `http://localhost:8005` |
| Auth | `http://localhost:8010` |

## Prerequisites

- Windows PowerShell
- Python 3.10+ or Python 3.13 as currently used locally
- Node.js and npm
- Installed Python dependencies for each service
- Installed frontend dependencies in `frontend/`
- A valid Mindee V2 API key and model IDs in `doc_ocr/.env`

This repository currently runs as a local development stack. The default database in `orchestrator/.env` points to:

```text
sqlite+aiosqlite:///c:/Users/mwamb/Desktop/face_matching/kyc.db
```

## Environment Files

### OCR

Create or update:

```text
doc_ocr/.env
```

Important values:

```env
MINDEE_V2_API_KEY=your_active_mindee_v2_key
MINDEE_MODEL_ID_ID_CARD=your_id_card_model_id
MINDEE_MODEL_ID_PASSPORT=your_passport_model_id
MINDEE_MODEL_ID_DRIVER_LICENSE=your_driver_license_model_id
MINDEE_MODEL_ID_INVOICE=your_invoice_model_id
MINDEE_MODEL_ID_RECEIPT=your_receipt_model_id
```

For the current ID card OCR model, this project has been using:

```env
MINDEE_MODEL_ID_ID_CARD=04e49df6-cc9c-4533-a745-2151bbdd7bca
```

### Orchestrator

Create or update:

```text
orchestrator/.env
```

Typical local values:

```env
DATABASE_URL=sqlite+aiosqlite:///c:/Users/mwamb/Desktop/face_matching/kyc.db
SECRET_KEY=replace-with-a-local-secret
OCR_SERVICE_URL=http://localhost:8001
FACE_SERVICE_URL=http://localhost:8002
MPESA_SERVICE_URL=http://localhost:8003
OTP_SERVICE_URL=http://localhost:8004
DEVICE_SERVICE_URL=http://localhost:8005
```

Optional email values:

```env
SENDGRID_API_KEY=
FROM_EMAIL=no-reply@example.com
FROM_NAME=KYC Verification System
```

If `SENDGRID_API_KEY` is empty, reports are still saved locally under `scratch/reports`.

## Install Dependencies

If dependencies are already installed, you can skip this section. If you are setting up from scratch, install the Python requirements service by service:

```powershell
cd C:\Users\mwamb\Desktop\face_matching
python -m pip install -r orchestrator\requirements.txt
python -m pip install -r doc_ocr\requirements.txt
python -m pip install -r core\auth\requirements.txt
python -m pip install -r core\database\requirements.txt
python -m pip install -r core\mailer\requirements.txt
python -m pip install -r core\pdf-generator\requirements.txt
python -m pip install -r core\scoring\requirements.txt
python -m pip install -r services\mpesa-parser\requirements.txt
python -m pip install -r services\otp\requirements.txt
python -m pip install -r services\device-fingerprint\requirements.txt
```

The face matching service may use its own virtual environment:

```powershell
cd C:\Users\mwamb\Desktop\face_matching\face-matching-system
python -m pip install -r requirements.txt
```

Install the frontend dependencies:

```powershell
cd C:\Users\mwamb\Desktop\face_matching\frontend
npm install
```

## Start The Full Stack

From the repository root:

```powershell
cd C:\Users\mwamb\Desktop\face_matching
.\start_all.ps1
```

Then open:

```text
http://localhost:3000
```

Logs are written to:

```text
C:\Users\mwamb\Desktop\face_matching\scratch\logs
```

## Manual Startup Commands

Use these if you want to start or restart one service by hand.

```powershell
cd C:\Users\mwamb\Desktop\face_matching\core\auth
python -m uvicorn main:app --host 127.0.0.1 --port 8010
```

```powershell
cd C:\Users\mwamb\Desktop\face_matching\doc_ocr
python api.py
```

```powershell
cd C:\Users\mwamb\Desktop\face_matching\face-matching-system
python api.py
```

```powershell
cd C:\Users\mwamb\Desktop\face_matching\services\mpesa-parser
python main.py
```

```powershell
cd C:\Users\mwamb\Desktop\face_matching\services\otp
python main.py
```

```powershell
cd C:\Users\mwamb\Desktop\face_matching\services\device-fingerprint
python main.py
```

```powershell
cd C:\Users\mwamb\Desktop\face_matching\orchestrator
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

```powershell
cd C:\Users\mwamb\Desktop\face_matching\frontend
npm run dev
```

## Main Workflow

1. Open the frontend at `http://localhost:3000`.
2. Create or log in to a user account.
3. Start a KYC session.
4. Upload an identity document.
5. Capture or submit the selfie/liveness frame.
6. Upload the M-Pesa statement PDF.
7. Complete OTP verification.
8. Submit device fingerprint details.
9. Finalise the KYC workflow.
10. Download the generated PDF report.

The report is generated without a PDF password and should open directly when clicked.

## Generated Files

Local runtime output is kept in `scratch/`:

```text
scratch/logs/       # Service stdout/stderr logs
scratch/reports/    # Generated KYC PDF reports
```

OCR-specific output may also be written under:

```text
doc_ocr/data/output/
```

## Useful Checks

Check whether a service is listening:

```powershell
netstat -ano | Select-String ':8001'
```

Check OCR docs:

```powershell
Invoke-WebRequest -Uri http://127.0.0.1:8001/docs -UseBasicParsing
```

Check orchestrator docs:

```powershell
Invoke-WebRequest -Uri http://127.0.0.1:8000/docs -UseBasicParsing
```

Inspect the latest OCR and face match database signals:

```powershell
cd C:\Users\mwamb\Desktop\face_matching
python scratch_db_check.py
```

Delete the test user used by the helper script:

```powershell
cd C:\Users\mwamb\Desktop\face_matching
python scratch_delete_user.py
```

## Testing

Run the scoring tests:

```powershell
cd C:\Users\mwamb\Desktop\face_matching
python -m unittest core.scoring.tests.test_engine
```

Run the local KYC test scripts:

```powershell
python test_kyc.py
python test_kyc_flow.py
python test_orchestrator.py
python test_otp_direct.py
```

Run frontend linting:

```powershell
cd C:\Users\mwamb\Desktop\face_matching\frontend
npm run lint
```

## Troubleshooting

### OCR returns subscription or 402 errors

Check `doc_ocr/.env` and confirm `MINDEE_V2_API_KEY` is active. Restart the OCR service after changing it.

### OCR extracts fields but confidence is 0%

Mindee may omit field-level confidence even when extraction succeeds. The backend treats successful extraction with fields as a valid OCR signal.

### A port is already in use

Find the PID:

```powershell
netstat -ano | Select-String ':8001'
```

Stop the process:

```powershell
Stop-Process -Id <PID> -Force
```

Then restart the service.

### PDF does not appear

Check:

```text
scratch/reports/
scratch/logs/orchestrator-8000.err.log
```

The KYC job must be finalised before the report is available.

## Notes

- `ARCHITECTURE.md` contains deeper service-by-service technical notes.
- `doc_ocr/README.md` contains OCR-specific details.
- `face-matching-system/README.md` contains face matching service details.
- Do not commit real `.env` secrets or API keys.
