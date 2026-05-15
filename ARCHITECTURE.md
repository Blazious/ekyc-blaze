# Monorepo Architecture Document: KYC Microservices

## Overview
This document provides a detailed technical analysis of two Python microservices for KYC (Know Your Customer) workflows:
1. **doc_ocr** - Document OCR and data extraction service
2. **face-matching-system** - Face matching and identity verification service

---

# SERVICE 1: Document OCR (doc_ocr)

## 1. Entry Point

**File:** `doc_ocr/main.py`

```python
if __name__ == "__main__":
    main()
```

**Framework:** Gradio (HTTP web framework with WebSocket support)

**Port:** 7860

**Execution:**
```bash
cd doc_ocr
python main.py
```

The entry point imports and calls `ui.gradio_app.main()`, which initializes the Gradio web interface.

---

## 2. Endpoints

### Single Main Endpoint: Document Processing

| Method | Path | Input Type | Returns |
|--------|------|-----------|---------|
| POST | `/process_document` (Gradio internal) | File upload (multipart) + Dropdown select | JSON + Formatted text |

**Gradio Interface Components:**

**Input:**
- `file_input`: File upload (`.jpg`, `.jpeg`, `.png`, `.pdf`)
  - Type: `gr.File(type="filepath")`
  - Accepts: Document image file
  
- `doc_type`: Dropdown selector
  - Type: `gr.Dropdown`
  - Options: `["passport", "driver_license", "id_card", "invoice", "receipt"]`
  - Default: `"passport"`

- `process_btn`: Button to trigger processing
- `clear_btn`: Button to clear form

**Output:**
- `output_text`: Formatted extracted information (string)
- `json_output`: Raw JSON payload (JSON object)

---

## 3. Core Logic — Step-by-Step Flow

When `process_document(file_path: str, doc_type: str)` is called:

### Step 1: Initialize KYCApp
**File:** `ui/gradio_app.py` - `KYCApp.__init__()`
- Loads configuration from `config/config.yaml`
- Loads environment variables from `.env`
- Validates Mindee API key
- Initializes three core processors:
  - `MindeeClient` - API communication
  - `DataCleaner` - Field standardization and cleaning
  - `DocumentParser` - High-level parsing wrapper

### Step 2: Parse Document
**File:** `src/document_parser.py` - `DocumentParser.parse()`
- Validates file exists at `file_path`
- Auto-detects document type if not specified (filename heuristic)
- Calls `mindee_client.parse_document(file_path, doc_type)`

### Step 3: Call Mindee API
**File:** `src/mindee_client.py` - `MindeeClient.parse_document()`
- Normalizes document type (e.g., "drivers_license" → "driver_license")
- Retrieves model ID from environment variables:
  - Environment variable naming: `MINDEE_MODEL_ID_<DOC_TYPE_UPPERCASE>`
  - Example: `MINDEE_MODEL_ID_PASSPORT`, `MINDEE_MODEL_ID_DRIVER_LICENSE`
- Creates Mindee API request with retry logic (max 3 attempts)
- Sends to Mindee V2 API via Mindee SDK
- **Timeout:** 60 seconds per request
- **Retry strategy:** Exponential backoff (2-10 second delays)

### Step 4: Format Mindee Response
**File:** `src/mindee_client.py` - `MindeeClient._format_response()`
- Extracts result from Mindee inference object
- Calls `_extract_result_fields()` to convert Mindee objects to plain dicts
- Filters out metadata keys: `field_type`, `indent_level`, `polygon`, `polygons`, `locations`, `bounding_box`, `page_id`, `page_index`
- Calculates confidence score (average of all field confidences)
- Extracts OCR text
- **Returns:** Dictionary with keys: `success`, `document_type`, `model_id`, `fields`, `confidence`, `ocr_text`, `raw_response`

### Step 5: Clean and Standardize Fields
**File:** `src/data_cleaner.py` - `DataCleaner.clean()`
- Standardizes field names using predefined mappings:
  - `id_number`: `id_number`, `identification_number`, `national_id`, `passport_number`, etc.
  - `surname`: `surname`, `last_name`, `family_name`, etc.
  - `given_names`: `given_names`, `first_name`, `forename`, etc.
  - `date_of_birth`: `date_of_birth`, `birth_date`, `dob`, etc.
  - `date_of_expiry`: `date_of_expiry`, `expiry_date`, `valid_until`, etc.
  - `nationality`: `nationality`, `citizenship`, `country`, etc.
  - `license_number`: `license_number`, `drivers_license_number`, etc.
- Filters out empty/null values
- Calls `_clean_field()` on each value with type-specific cleaning:
  - **Dates:** Attempts multiple date formats (`%Y-%m-%d`, `%d/%m/%Y`, `%m/%d/%Y`, `%Y%m%d`), normalizes to `YYYY-MM-DD`
  - **Names:** Capitalization, removes special characters, proper spacing
  - **IDs:** Uppercase, removes all non-alphanumeric characters
  - **Emails:** Validates format, lowercases
  - **Phones:** Validates minimum 8 digits
  - **Nationality:** Normalizes to country codes or country names
  - **Generic:** Removes special characters, preserves words, hyphens, dots

### Step 6: Validate Cleaned Fields
**File:** `src/data_cleaner.py` - `DataCleaner.validate()`
- Checks for required fields based on document type
- Returns validation status and list of issues

### Step 7: Save Output
**File:** `ui/gradio_app.py` - `KYCApp.process_document()`
- Creates output payload:
  ```python
  {
    "document_type": str,
    "source_file": str,
    "extracted_data": dict,
    "validation": dict,
    "confidence": float,
    "ocr_text": str,
    "processing_time": ISO8601 datetime,
    "using_mindee": True
  }
  ```
- Saves JSON to `data/output/kyc_extract_<timestamp>.json`
- Calls `_format_output()` to create human-readable text output
- **Returns:** Tuple of (formatted_text: str, output_data: dict)

### Key Functions Call Chain:
```
KYCApp.process_document()
  └─> DocumentParser.parse()
      └─> MindeeClient.parse_document()
          └─> MindeeClient._format_response()
              ├─> _extract_result_fields()
              ├─> _calculate_confidence()
              └─> _extract_ocr_text()
      └─> DataCleaner.clean()
          └─> _clean_field() [recursively for each field]
      └─> DataCleaner.validate()
      └─> save_json() to disk
```

---

## 4. Models and Data Structures

### MindeeClient Response Format

```python
# Success response
{
  "success": bool,
  "document_type": str,
  "model_id": str,
  "fields": Dict[str, Any],  # Cleaned field data
  "confidence": float,        # 0.0 to 1.0
  "ocr_text": str,
  "raw_response": str
}

# Error response
{
  "success": False,
  "error": str,
  "document_type": str,
  "model_id": str,
  "fields": {}
}
```

### Extracted Fields Structure

Field structure varies by document type but typically includes:

**Passport fields:**
- `id_number`: str (passport number)
- `surname`: str
- `given_names`: str
- `date_of_birth`: str (YYYY-MM-DD)
- `date_of_expiry`: str (YYYY-MM-DD)
- `nationality`: str
- `mrz_line1`: str (machine-readable zone)
- `mrz_line2`: str

**Driver License fields:**
- `license_number`: str
- `surname`: str
- `given_names`: str
- `date_of_birth`: str (YYYY-MM-DD)
- `date_of_expiry`: str (YYYY-MM-DD)
- `issue_date`: str (YYYY-MM-DD)

**ID Card fields:**
- `id_number`: str
- `surname`: str
- `given_names`: str
- `date_of_birth`: str (YYYY-MM-DD)
- `nationality`: str

**Invoice fields:**
- `invoice_number`: str
- `issue_date`: str (YYYY-MM-DD)
- `due_date`: str (YYYY-MM-DD)
- `supplier`: dict (name, address, etc.)
- `client`: dict (name, address, etc.)
- `total`: float
- `line_items`: list of dict

**Receipt fields:**
- `merchant_name`: str
- `transaction_date`: str (YYYY-MM-DD)
- `total_amount`: float
- `items`: list of dict

### Final Output Payload Structure

```python
{
  "document_type": str,           # "passport", "driver_license", etc.
  "source_file": str,             # Original filename
  "extracted_data": {
    "id_number": str,
    "surname": str,
    "given_names": str,
    "date_of_birth": str,
    # ... other standardized fields
  },
  "validation": {
    "is_valid": bool,
    "issues": [str, ...]            # List of validation issues
  },
  "confidence": float,             # Average confidence 0.0-1.0
  "ocr_text": str,                 # Raw OCR text from Mindee
  "processing_time": str,          # ISO8601 timestamp
  "using_mindee": True
}
```

### Configuration (config.yaml)

```yaml
mindee:
  api:
    timeout: 60
    max_retries: 3
    retry_delay: 1
  models:
    passport:
      label: "Passport"
      model_id_env: "MINDEE_MODEL_ID_PASSPORT"
    driver_license:
      model_id_env: "MINDEE_MODEL_ID_DRIVER_LICENSE"
    id_card:
      model_id_env: "MINDEE_MODEL_ID_ID_CARD"
    invoice:
      model_id_env: "MINDEE_MODEL_ID_INVOICE"
    receipt:
      model_id_env: "MINDEE_MODEL_ID_RECEIPT"
  document_types:
    passport:
      confidence_threshold: 0.7
    driver_license:
      confidence_threshold: 0.7
    id_card:
      confidence_threshold: 0.7
    invoice:
      confidence_threshold: 0.7
    receipt:
      confidence_threshold: 0.7

output:
  formats: ["json", "csv"]
  save_raw_response: true
  timestamp_format: "%Y%m%d_%H%M%S"

logging:
  level: "INFO"
  format: "{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}"
  rotation: "500 MB"
  retention: "10 days"
```

---

## 5. Dependencies

**Core Dependencies (from requirements.txt):**

```
mindee==4.34.0              # Mindee V2 API client (OCR, data extraction)
gradio==6.9.0               # Web UI framework
python-dotenv==1.2.2        # Environment variable loading
PyYAML==6.0.3               # YAML config parsing
loguru==0.7.3               # Advanced logging with file rotation
tenacity==9.1.4             # Retry logic with exponential backoff
```

**Key Package Roles:**
- **mindee**: Handles all API communication with Mindee V2 models; converts PDFs and images to structured data
- **gradio**: HTTP web server with file upload handling; Gradio handles request parsing and response serialization
- **loguru**: Logging to console and rotating file logs (`logs/app.log`)
- **tenacity**: Decorator-based retry mechanism on API failures
- **PyYAML**: Reads `config.yaml` for model paths and settings
- **python-dotenv**: Loads `.env` file for API keys and model IDs

---

## 6. Virtual Environment

**Location:** NOT precreated; must be created manually

**Setup Steps:**
```bash
cd doc_ocr

# Create venv
python -m venv venv

# Activate
# Windows:
venv\Scripts\activate
# Unix/Mac:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

**Verification:**
```bash
python -c "import mindee; print(mindee.__version__)"
```

---

## 7. File Handling

**Input File Acceptance:**
- **Formats:** `.jpg`, `.jpeg`, `.png`, `.pdf`
- **Source:** File upload via Gradio UI
- **Input type:** `gr.File(type="filepath")` provides a temporary file path
- **File path provided to:** `DocumentParser.parse(file_path: str)`

**Input Processing:**
- File existence validated: `Path(file_path).exists()`
- File read by Mindee SDK (handles PDF and image parsing internally)
- Mindee supports multi-page PDFs (processes each page, returns consolidated data)
- No file size limits enforced at application level (server/upload limits may apply)

**Output File Handling:**
- Extracted JSON saved to `data/output/kyc_extract_<YYYYMMDD_HHMMSS>.json`
- Directory created automatically: `data/output/` by `create_directories()`
- Each extraction creates new timestamped file
- No cleanup/archival logic implemented

**File Path Constants:**
```python
BASE_DIR = Path(__file__).resolve().parent.parent  # doc_ocr/
OUTPUT_DIR = BASE_DIR / "data" / "output"
LOG_DIR = BASE_DIR / "logs"
CONFIG_PATH = BASE_DIR / "config" / "config.yaml"
ENV_PATH = BASE_DIR / ".env"
```

---

## 8. Success Response Format

**HTTP Status:** 200 OK (Gradio)

**Response Content-Type:** application/json (for `json_output`)

**JSON Structure:**
```json
{
  "document_type": "passport",
  "source_file": "my_passport.jpg",
  "extracted_data": {
    "id_number": "123456789",
    "surname": "Smith",
    "given_names": "John",
    "date_of_birth": "1990-05-15",
    "date_of_expiry": "2032-05-14",
    "nationality": "GB"
  },
  "validation": {
    "is_valid": true,
    "issues": []
  },
  "confidence": 0.92,
  "ocr_text": "[raw OCR text from Mindee...]",
  "processing_time": "2026-03-31T09:05:40.123456",
  "using_mindee": true
}
```

**Formatted Text Output:**
```
============================================================
KYC DOCUMENT EXTRACTION RESULTS
============================================================
Document Type: Passport
Confidence Score: 92.00%
Validation Status: PASSED

EXTRACTED INFORMATION
------------------------------------------------------------
Id Number: 123456789
Surname: Smith
Given Names: John
Date Of Birth: 1990-05-15
Date Of Expiry: 2032-05-14
Nationality: GB

Results saved to: data/output/kyc_extract_20260331_090540.json
```

---

## 9. Failure Response Format

**HTTP Status:** 200 OK (Gradio always returns 200 with error in message)

**JSON Structure (Error Case):**
```json
{
  "success": false,
  "error": "No model ID configured for document type 'passport'. Set MINDEE_MODEL_ID_PASSPORT in your environment or .env file.",
  "document_type": "passport",
  "model_id": null,
  "fields": {}
}
```

**Formatted Text Output (Error Case):**
```
Please upload a document first.
```

Or:

```
Error processing document: [error message here]
```

**Common Error Scenarios:**

| Scenario | Error Message |
|----------|---------------|
| No file uploaded | "Please upload a document first." |
| Invalid API key | "Mindee API key not configured" (raised at init) |
| Missing model ID env var | "No model ID configured for document type 'X'" |
| Mindee API timeout | "Request timeout after 60 seconds" |
| Mindee API error | "Mindee API error: [details]" |
| Unsupported file format | Mindee API returns error |
| File not found | "File not found: [path]" |
| Corrupted PDF/image | "Error extracting data: [Mindee SDK error]" |

**Error Handling:**
- Errors logged to: `logs/app.log`
- Errors displayed in UI textbox
- No stack traces shown to user (logged only)
- Transient errors (network, API) retried automatically (max 3 times)

---

## 10. Shared Data or State

**Current State Between Services:** NONE

**No Cross-Service Calls:** The OCR service does not currently interact with the face-matching-system

**Shared Resources:**
- Local filesystem (separate output directories)
- No database
- No message queue
- No shared configuration

**Potential Future Sharing Points:**
1. Both services may need the same document image (for OCR and face extraction)
2. Document ID from OCR could be associated with face match result
3. Shared logging/audit trail
4. Shared authentication/authorization

---

---

# SERVICE 2: Face Matching System (face-matching-system)

## 1. Entry Point

**File:** `face-matching-system/app.py`

**Framework:** Gradio (HTTP web framework with WebSocket support)

**Port:** 7860 (default, can be changed; currently hardcoded to localhost 127.0.0.1)

**Execution:**
```bash
cd face-matching-system

# Activate venv (already exists)
venv310\Scripts\activate  # Windows
# or
source venv310/bin/activate  # Unix/Mac

python app.py
```

**Startup Sequence:**
1. Imports config and utilities
2. Initializes `FaceMatcher` (loads InsightFace model)
3. Initializes `ImageProcessor`
4. Creates Gradio interface with `create_interface()`
5. Launches server on `127.0.0.1:7860` with auto-browser opening

---

## 2. Endpoints

### Single Interactive Endpoint: Face Comparison

| Method | Path | Input Type | Returns |
|--------|------|-----------|---------|
| POST | `/compare_faces` (Gradio internal) | 2x Image uploads + Slider | Image + Text message |

**Gradio Interface Components:**

**Inputs:**

1. **document_input**: Image upload (document photo)
   - Type: `gr.Image(type="pil", sources=["upload"])`
   - Accepts: JPG, PNG (no multi-select, single image)
   - Change trigger: `document_input.change()` → `process_document_image()`
   - Output: Processed image with face bounding box + status message

2. **selfie_input**: Image upload (selfie photo)
   - Type: `gr.Image(type="pil", sources=["upload", "webcam"])`
   - Accepts: JPG, PNG from file or live webcam
   - Change trigger: `selfie_input.change()` → `process_selfie()`
   - Output: Processed image with face bounding box + status message

3. **threshold_slider**: Similarity threshold
   - Type: `gr.Slider(minimum=0.5, maximum=0.9, value=0.65, step=0.01)`
   - Range: 0.5 to 0.9
   - Default: 0.65 (configurable via `Config.SIMILARITY_THRESHOLD`)
   - Purpose: Controls strictness of face matching

4. **compare_btn**: Trigger comparison
   - Type: `gr.Button(variant="primary")`
   - Click trigger: `compare_btn.click()` → `compare_faces()`

**Outputs:**

1. **comparison_output**: Comparison visualization
   - Type: `gr.Image(type="numpy")`
   - Content: Side-by-side document and selfie with similarity overlay

2. **result_message**: Comparison result message
   - Type: `gr.Textbox(interactive=False, lines=5)`
   - Content: Match/no-match status, confidence level, similarity score

---

## 3. Core Logic — Step-by-Step Flow

### Step 1: Initialize Face Matcher
**File:** `app.py` - Module-level initialization
**Calls:** `FaceMatcher.__init__()`

```python
face_matcher = FaceMatcher(
    model_name=Config.INSIGHTFACE_MODEL,    # "buffalo_l"
    det_size=Config.DET_SIZE,               # (640, 640)
    device_id=-1                            # -1 = CPU, 0+ = GPU
)
```

**What happens inside `FaceMatcher.__init__()`:**
- **File:** `utils/face_matcher.py` - `FaceMatcher.__init__()`
- Initializes `FaceAnalysis` from insightface library
- Calls `app.prepare(ctx_id=device_id, det_size=det_size)`
- Downloads pre-trained model (buffalo_l) if needed (~400-500 MB) on first run
- Model location: `~/.insightface/models/` (insightface cache)
- Logs successful initialization or raises exception

### Step 2: Process Document Image (On Upload)
**File:** `app.py` - `process_document_image(document)`

**Input:** PIL Image or numpy array

**Steps:**
1. **Validate:** Check if document is None → return error
2. **Convert to BGR numpy array:**
   - If PIL Image: convert to numpy, then RGB→BGR
   - If already numpy: use as-is
   - Ensure BGR format for OpenCV/face detection
3. **Preprocess:** Call `image_processor.preprocess_image()`
   - **File:** `utils/image_processor.py` - `ImageProcessor.preprocess_image()`
   - Resize down if larger than `Config.MAX_IMAGE_SIZE` (1024 px)
   - Maintains aspect ratio
   - Returns: Preprocessed BGR numpy array
4. **Draw Face Boxes:** Call `face_matcher.draw_face_boxes(doc_image, color=(0,255,0))`
   - **File:** `utils/face_matcher.py` - `FaceMatcher.draw_face_boxes()`
   - Calls `self.app.get(image)` to detect faces
   - Draws green rectangles around each face with confidence scores
   - Returns: Image with bounding boxes drawn (still BGR)
5. **Convert back to RGB:** `cv2.cvtColor(doc_with_box, cv2.COLOR_BGR2RGB)`
   - Gradio displays RGB, so convert before returning
6. **Check Face Detection:** Call `face_matcher.extract_face_embedding(doc_image)`
   - Detects if face exists (returns embedding or None)
7. **Return:** Tuple of (display_image (RGB numpy array), status_message (str))
   - Status: "✅ Face detected in document" or "⚠️ No face detected in document image"

### Step 3: Process Selfie Image (On Upload)
**File:** `app.py` - `process_selfie(selfie)`

**Identical flow to Step 2:**
1. Validate input
2. Convert to BGR numpy array
3. Preprocess
4. Draw bounding boxes (green)
5. Extract face embedding (validation only)
6. Return (display_image (RGB), status_message: "✅ Face detected in selfie" or warning)

### Step 4: Compare Faces (On Button Click)
**File:** `app.py` - `compare_faces(document, selfie, threshold)`

**Inputs:**
- `document`: PIL Image (from document_input)
- `selfie`: PIL Image (from selfie_input)
- `threshold`: float (from threshold_slider, e.g., 0.65)

**Steps:**

1. **Validate Inputs:**
   - Return error if either image is None

2. **Convert Images to BGR numpy arrays:**
   - Apply same image conversion as Steps 2-3
   - Apply preprocessing (resize if needed)

3. **Match Faces:** Call `face_matcher.match_document_and_selfie(doc_image, selfie_image, threshold)`
   - **File:** `utils/face_matcher.py` - `FaceMatcher.match_document_and_selfie()`
   - Calls:
     - `extract_face_embedding(document_image)` → embedding1 (512-dim vector or None)
     - `extract_face_embedding(selfie_image)` → embedding2 (512-dim vector or None)
     - `compare_faces(embedding1, embedding2)` → similarity score (0.0 to 1.0)
   - Returns dictionary:
     ```python
     {
       'match': bool,                      # similarity >= threshold
       'similarity': float,                # 0.0 to 1.0 (cosine sim normalized)
       'document_face_detected': bool,
       'selfie_face_detected': bool,
       'message': str                      # "✅ Match successful!" or "❌ Match failed"
     }
     ```

4. **Extract Face Embeddings:** `extract_face_embedding(image: np.ndarray) → Optional[np.ndarray]`
   - **File:** `utils/face_matcher.py` - `FaceMatcher.extract_face_embedding()`
   - Calls `self.app.get(image)` to run InsightFace detection and embedding
   - Returns list of detected faces with embeddings
   - If multiple faces: selects largest face by area
   - Returns: embedding (512-dim numpy array) or None if no face

5. **Compare Embeddings:** `compare_faces(embedding1: np.ndarray, embedding2: np.ndarray) → float`
   - **File:** `utils/face_matcher.py` - `FaceMatcher.compare_faces()`
   - Computes cosine similarity: `dot(e1, e2) / (norm(e1) * norm(e2))`
   - Cosine similarity range: [-1, 1]
   - Normalizes to [0, 1]: `(similarity + 1) / 2`
   - Returns: normalized similarity float

6. **Create Visualization:** Call `image_processor.draw_comparison(doc_image, selfie_image, similarity, match)`
   - **File:** `utils/image_processor.py` - `ImageProcessor.draw_comparison()`
   - Resizes both images to height=400, maintains aspect ratio
   - Adds labels: "Document", "Selfie"
   - Adds similarity text with color:
     - Green if match=True
     - Red if match=False
   - Horizontally concatenates images
   - Returns: Combined BGR numpy array

7. **Convert Image to RGB:** `cv2.cvtColor(comparison, cv2.COLOR_BGR2RGB)`
   - Convert for Gradio display (expects RGB)

8. **Build Result Message:**
   ```
   ✅ Match successful! Similarity: 82.45%\n\nConfidence: Very High (Score: 82.45%)
   ```
   Or:
   ```
   ❌ Match failed. Similarity: 45.30% (Threshold: 65%)
   ```
   - Confidence level determined by similarity:
     - > 0.80: "Very High"
     - > 0.65: "High"
     - > 0.50: "Medium"
     - ≤ 0.50: "Low"

9. **Save Result Image:** `cv2.imwrite(result_path, comparison)`
   - **Path:** `outputs/comparison_<YYYYMMDD_HHMMSS>.jpg`
   - Saves comparison image for logging/audit

10. **Return:** Tuple of (comparison_image (RGB numpy array), result_message (str))

**Key Functions Call Chain:**
```
compare_faces()
  ├─> convert images to BGR numpy arrays
  ├─> image_processor.preprocess_image()
  ├─> face_matcher.match_document_and_selfie()
  │   ├─> extract_face_embedding(doc_image)
  │   │   └─> self.app.get(image)  [InsightFace]
  │   ├─> extract_face_embedding(selfie_image)
  │   │   └─> self.app.get(image)  [InsightFace]
  │   └─> compare_faces(embedding1, embedding2)
  │       └─> cosine_similarity + normalization
  ├─> image_processor.draw_comparison()
  │   └─> cv2.hstack() [side-by-side]
  ├─> cv2.imwrite() [save to outputs/]
  └─> return (comparison_image, result_message)
```

---

## 4. Models and Data Structures

### InsightFace Model Details

**Model Name:** `buffalo_l` (configured in `Config.INSIGHTFACE_MODEL`)

**Model Type:** Combined detector + recognizer
- **Detection:** RetinaFace-based face detection
- **Recognition:** ArcFace-based face embedding generation

**Face Detection Output:**
```python
# From app.get(image)
[
  Face(
    bbox: np.array([x1, y1, x2, y2]),           # Bounding box coordinates
    kps: np.array(...),                         # 5 facial keypoints
    det_score: float,                           # Detection confidence 0-1
    embedding: np.array([...]),                 # 512-dim embedding vector
    gender: int,                                # 0=Female, 1=Male (optional)
    age: int,                                   # Estimated age (optional)
    embedding_norm: float                       # Norm of embedding
  ),
  ...  # Additional faces if multiple detected
]
```

### Similarity Score Calculation

**Formula:**
```
cosine_similarity = dot(embedding1, embedding2) / (norm(embedding1) * norm(embedding2))
  # Range: [-1, 1]

normalized_similarity = (cosine_similarity + 1) / 2
  # Range: [0, 1]
  # 0 = completely different
  # 0.5 = orthogonal
  # 1.0 = identical
```

**Threshold Interpretation:**
```
threshold = 0.65 (configurable, default from Config)
  if similarity >= threshold: MATCH
  else: NO MATCH
```

**Typical Threshold Values:**
- 0.5: Very lenient (high false positives)
- 0.65: Moderate (recommended default)
- 0.75: Strict (low false positives, may reject legitimate matches)
- 0.9: Very strict (may reject same person with different expressions/angles)

### Match Result Dictionary

```python
{
  'match': bool,                      # True if similarity >= threshold
  'similarity': float,                # 0.0-1.0 normalized cosine similarity
  'document_face_detected': bool,     # True if face found in document
  'selfie_face_detected': bool,       # True if face found in selfie
  'message': str                      # Human-readable result message
}
```

**Example Success Result:**
```json
{
  "match": true,
  "similarity": 0.8245,
  "document_face_detected": true,
  "selfie_face_detected": true,
  "message": "✅ Match successful! Similarity: 82.45%"
}
```

**Example Failure Result:**
```json
{
  "match": false,
  "similarity": 0.4530,
  "document_face_detected": true,
  "selfie_face_detected": true,
  "message": "❌ Match failed. Similarity: 45.30% (Threshold: 65%)"
}
```

### Configuration (config.py)

```python
class Config:
    # Model configuration
    INSIGHTFACE_MODEL = 'buffalo_l'          # Model variant
    DET_SIZE = (640, 640)                    # Detection input size
    
    # Face matching thresholds
    SIMILARITY_THRESHOLD = 0.65              # Default threshold 0.0-1.0
    
    # Image processing
    MAX_IMAGE_SIZE = 1024                    # Max image dimension (pixels)
    JPEG_QUALITY = 95                        # JPEG quality for saving
    
    # Output
    OUTPUT_DIR = 'outputs'                   # Comparison images directory
```

---

## 5. Dependencies

**Core Dependencies (from requirements.txt):**

```
insightface==0.7.3                  # Face detection & recognition
onnxruntime>=1.20.0,<2.0.0         # ONNX model runtime (insightface dependency)
opencv-python==4.8.1.78             # Image processing
gradio==4.8.0                       # Web UI framework
numpy==1.24.3                       # Numerical computing
Pillow==10.1.0                      # Image library
scipy==1.11.4                       # Scientific computing (cosine similarity)
```

**Key Package Roles:**

| Package | Version | Purpose | Used In |
|---------|---------|---------|---------|
| **insightface** | 0.7.3 | Face detection (RetinaFace) & embedding (ArcFace) | `FaceMatcher` |
| **onnxruntime** | ≥1.20.0 | Runtime for ONNX models (models are ONNX format) | insightface dependency |
| **opencv-python** | 4.8.1.78 | Image I/O, resize, color space conversion, drawing | `ImageProcessor`, `FaceMatcher` |
| **gradio** | 4.8.0 | Web UI, file upload, image display | `app.py` main interface |
| **numpy** | 1.24.3 | Array operations, linear algebra, cosine similarity | All modules |
| **Pillow** | 10.1.0 | PIL Image handling, image format conversion | `ImageProcessor` |
| **scipy** | 1.11.4 | Spatial functions (distance metrics) | Potentially for cosine similarity |

**Note on Dependency Installation:**

The `install_all.bat` batches dependencies in specific order due to compatibility:
1. numpy first (foundation)
2. onnxruntime (specialized, heavy binary)
3. opencv-python
4. insightface (needs numpy + onnxruntime)
5. gradio, Pillow, scipy

**Virtual Environment Status:**
- **Precreated:** Yes (`venv310/` folder exists)
- **State:** Fully populated with all packages installed
- **Python Version:** 3.10 (indicated by directory name `venv310`)

---

## 6. Virtual Environment

**Location:** `face-matching-system/venv310/`

**Status:** Pre-created and pre-populated with dependencies

**Structure:**
```
venv310/
├── pyvenv.cfg
├── Include/
├── Lib/
│   └── site-packages/           # All installed packages
│       ├── insightface/         # Face detection/recognition models
│       ├── cv2/                 # OpenCV
│       ├── gradio/
│       ├── numpy/
│       ├── PIL/
│       ├── scipy/
│       ├── onnxruntime/
│       └── [other dependencies]
├── Scripts/
│   ├── activate.bat
│   ├── Activate.ps1
│   ├── deactivate.bat
│   └── [other executables]
└── share/
```

**Activation:**

Windows (PowerShell):
```powershell
.\venv310\Scripts\Activate.ps1
```

Windows (CMD):
```cmd
venv310\Scripts\activate.bat
```

Unix/Mac:
```bash
source venv310/bin/activate
```

**Verification:**
```bash
python --version
pip list | grep -i insightface
```

**Model Cache:**

First time `FaceAnalysis` is initialized, models are downloaded to:
```
~/.insightface/models/
```

Model files (~500 MB for buffalo_l):
- Detection model (RetinaFace)
- Recognition model (ArcFace)
- Gaze detection model
- etc.

This is a one-time download; subsequent runs use cached models.

---

## 7. File Handling

**Input File Acceptance:**

**Document Image:**
- **Format:** JPG, PNG (implied by Gradio limitations, not explicitly validated)
- **Source:** File upload only (`sources=["upload"]`)
- **Type provided to Gradio:** `gr.Image(type="pil")`
- **Conversion in code:** PIL Image → numpy array (BGR)
- **Max size:** Enforced by `Config.MAX_IMAGE_SIZE` (1024 px)
  - Images larger than 1024 px on any dimension get resized down proportionally

**Selfie Image:**
- **Format:** JPG, PNG
- **Sources:** File upload OR live webcam (`sources=["upload", "webcam"]`)
- **Type provided to Gradio:** `gr.Image(type="pil")`
- **Conversion in code:** PIL Image → numpy array (BGR)
- **Max size:** Same as document (1024 px)

**Image Preprocessing Flow:**
```python
def preprocess_image(image: Union[np.ndarray, Image.Image, str], max_size: int = 1024) -> np.ndarray:
  # 1. Load if path string provided (not used in current UI)
  # 2. Convert PIL → numpy array
  # 3. Convert RGB → BGR if needed
  # 4. Resize if max(height, width) > max_size
  # 5. Return BGR numpy array
```

**Output File Handling:**

**Comparison Images:**
- **Path:** `outputs/comparison_<YYYYMMDD_HHMMSS>.jpg`
- **Format:** JPEG (BGR format)
- **Created in:** `compare_faces()` via `cv2.imwrite()`
- **Directory creation:** Created automatically by `Config.OUTPUT_DIR = 'outputs'` with `os.makedirs(..., exist_ok=True)`

**No JSON Output:** Current implementation does NOT save JSON results to disk (unlike OCR service)
- Only images saved to `outputs/`
- Results are returned as Gradio UI outputs (image + text)
- For audit trail, must be added in orchestration layer

---

## 8. Success Response Format

**HTTP Status:** 200 OK (Gradio)

**Response Type:** Multi-part (image + text message)

**Return Structure (Tuple):**
```python
(comparison_image: np.ndarray, result_message: str)
```

**Comparison Image:**
- **Format:** RGB numpy array (height, width, 3)
- **Content:** Side-by-side document and selfie photos
  - Left: Document photo with label "Document" and green face bounding box
  - Right: Selfie with label "Selfie" and green face bounding box
  - Similarity score overlay on selfie side
  - Height normalized to 400 px, aspect ratio maintained
  - Example dimensions: (400, 800, 3) for two 400x400 images

**Result Message (Text):**

**Format (Match Success):**
```
✅ Match successful! Similarity: 82.45%

Confidence: Very High (Score: 82.45%)
```

**Format (Match Failure):**
```
❌ Match failed. Similarity: 45.30% (Threshold: 65%)

Confidence: Low (Score: 45.30%)
```

**Format (No Face in Document):**
```
No face detected in document image
```

**Format (No Face in Selfie):**
```
No face detected in selfie
```

**Confidence Level Mapping:**
```
similarity > 0.80 → "Very High"
similarity > 0.65 → "High"
similarity > 0.50 → "Medium"
similarity ≤ 0.50 → "Low"
```

**Visualization Details:**

Function: `ImageProcessor.draw_comparison()`

```python
# Create side-by-side comparison
doc_resized = ImageProcessor.resize_to_height(document_img, 400)
selfie_resized = ImageProcessor.resize_to_height(selfie_img, 400)

# Add text overlays
cv2.putText(doc_with_text, "Document", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
cv2.putText(selfie_with_text, "Selfie", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)

# Add similarity on selfie
cv2.putText(selfie_with_text, f"Similarity: {similarity:.1%}", (10, height - 20), ...)

# Combine horizontally
combined = np.hstack([doc_with_text, selfie_with_text])
```

---

## 9. Failure Response Format

**HTTP Status:** 200 OK (Gradio always returns 200)

**Return Structure (Tuple):**
```python
(None, error_message: str)
```

**Error Message Examples:**

| Scenario | Error Message |
|----------|---------------|
| No document uploaded | "Please upload both document image and selfie" |
| No selfie uploaded | "Please upload both document image and selfie" |
| No face in document | "No face detected in document image" |
| No face in selfie | "No face detected in selfie" |
| Face detection error | "Error: [exception message]" |
| Image processing error | "Error: [exception message]" |
| Insightface initialization error | Exception raised at startup (app won't start) |

**Error Handling:**
- Errors logged to console (logging level: INFO)
- User-facing error messages in result_message textbox
- Exception tracebacks logged but not shown to user
- Transient errors are not retried (no automatic recovery)

**Early Validation Errors:**

```python
if document is None or selfie is None:
    return None, "Please upload both document image and selfie"
```

**Face Detection Failures:**

```python
if result['document_face_detected'] is False:
    result['message'] = "No face detected in document image"
    return result
```

---

## 10. Shared Data or State

**Current State Between Services:** NONE

**No Cross-Service Calls:** The face-matching service does not currently interact with doc_ocr

**Shared Resources:**
- Local filesystem (separate output directories)
- No database
- No message queue
- No shared configuration (separate config.py vs config.yaml)
- No shared environment variables (except potentially API keys if later needed)

**Potential Future Sharing Points:**
1. Document image from OCR could be used as "document_image" input to face matcher
2. Document ID extracted by OCR could tag the face match result
3. Combined KYC result: OCR data + face match verdict
4. Shared audit logging
5. Shared authentication/authorization

---

---

# INTEGRATION ANALYSIS

## 11. Integration Map — ASCII Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                        API GATEWAY                              │
│  (FastAPI + Orchestrator Layer)                                 │
│  POST /kyc/verify                                               │
│  - Accepts: document_image, selfie_image, document_type         │
│  - Returns: Combined KYC result                                 │
└────────────────────┬──────────────────────────────────────────┘
                     │
         ┌───────────┴──────────────┐
         │                          │
         ▼                          ▼
    ┌────────────────────┐    ┌─────────────────────┐
    │   DOC_OCR SERVICE  │    │ FACE_MATCHING SVCE  │
    │  (Port 7860)       │    │  (Port 7860)        │
    │                    │    │                     │
    │  POST /process_doc │    │ POST /compare_faces │
    │  ├─ Input: PDF     │    │ ├─ Input: 2 images  │
    │  ├─ Process        │    │ ├─ Process          │
    │  └─ Output: JSON   │    │ └─ Output: Match    │
    │      - Extracted   │    │    - Score: 0-1     │
    │        fields      │    │    - Result img     │
    │      - Confidence  │    │                     │
    │                    │    │                     │
    │  Mindee API ────┐  │    │  InsightFace Model  │
    │  (Online)      │  │    │  (Local)            │
    └────────────────┼──┘    └─────────────────────┘
                     │
                     ▼
              ┌────────────────┐
              │ Mindee V2 API  │
              │  (External)    │
              └────────────────┘


SHARED INPUTS:
  - document_image: JPG/PNG of ID document
    └─> Sent to: OCR (for text extraction)
    └─> Sent to: Face Matcher (for face detection/matching)

  - selfie_image: JPG/PNG of person's face
    └─> Sent to: Face Matcher (for matching against document)

  - document_type: "passport", "driver_license", etc.
    └─> Sent to: OCR (selects Mindee model)
    └─> OPTIONAL for: Face Matcher (could filter face type)
```

---

## 12. Shared Inputs

**Inputs Needed by API Gateway (Collected Once):**

| Input | Type | Constraints | Used By |
|-------|------|-------------|---------|
| **document_image** | File (JPG/PNG) or Base64 | < 10 MB (typical), JPG/PNG format | OCR + Face Matcher |
| **selfie_image** | File (JPG/PNG) or Base64 | < 10 MB, JPG/PNG format | Face Matcher only |
| **document_type** | String enum | "passport", "driver_license", "id_card", "invoice", "receipt" | OCR only (determines Mindee model) |
| **similarity_threshold** | Float (optional) | 0.5 - 0.9, default 0.65 | Face Matcher only |
| **kyc_session_id** | String (optional) | UUID or request ID | Audit trail, correlating both service calls |

**How Document Image Is Used:**

**OCR Service:**
- File uploaded as form data
- Passed to Mindee API for text/data extraction
- Extracts: ID number, name, DOB, expiry, nationality, etc.

**Face Matching Service:**
- Same file, but used for face detection only
- Extracts face embedding from document photo
- Used as one side of face comparison (document_embedding vs selfie_embedding)

**Data Flow:**
```
API Gateway receives:
  - document_image (PNG/JPG)
  - selfie_image (PNG/JPG)
  - document_type (e.g., "passport")

Sends to OCR Service:
  - document_image → Mindee API → Extracted fields (name, DOB, etc.)

Sends to Face Matcher Service:
  - document_image → Face Detection → Face embedding
  - selfie_image → Face Detection → Face embedding
  - Compare embeddings → Similarity score → Match verdict
```

---

## 13. Sequencing — Sequential vs. Parallel

### Recommended Execution Pattern: PARALLEL with Orchestration

```
START
  │
  ├─────────────────┬─────────────────────┐
  │                 │                     │
  ▼                 ▼                     ▼
Task1: OCR      Task2: Face Match    Task3: Validate
(doc_image)     (doc_image +         (Result)
│               selfie_image)        │
│ Returns:      │ Returns:           │
│ - Extracted   │ - Similarity score │
│   fields      │ - Match verdict    │
│ - Confidence  │ - Comparison img   │
│               │                    │
└─────────────────┴────────────────────┘
                  │
                  ▼ (Wait for all)
              COMBINE RESULTS
                  │
                  ▼
            Return to Client

Time: ~3-5 seconds for both tasks in parallel
      vs. ~6-10 seconds if sequential
```

### Execution Sequence Options:

**Option A: PARALLEL (Recommended)**
```
START
  ↓
[OCR Service] ──→ Extracted Data
    ↓            ├─ ID Number
    ↓            ├─ Name
[Face Match] ──→ Match Result
    ↓            ├─ Similarity: 0.82
    └─→ COMBINE  ├─ Verdict: MATCH
        └──────→ Return unified KYC result
```

**Pros:**
- Faster total time (parallel execution)
- Better UX (results come simultaneously)
- Scalable (can run on separate servers)

**Cons:**
- More complex orchestration code
- Requires async/concurrent task handling

**Option B: SEQUENTIAL (If face match depends on OCR result)**
```
START
  ↓
[OCR Service] ──→ Extract ID Number
  ↓
[Face Match] ──→ Use ID number to look up reference photo?
  ↓
[Validate & Combine]
  ↓
Return KYC result
```

**Pros:**
- Simpler code (linear flow)
- Face match could use OCR data (ID number for lookup)

**Cons:**
- Slower total time (sequential wait)
- Wastes time (face matching doesn't depend on OCR extraction)

### Recommended Orchestration:

**Pattern: PARALLEL Tasks with Validation Gate**

```python
# Pseudocode for orchestrator
async def verify_kyc(document_image, selfie_image, document_type):
    # Start both tasks in parallel
    ocr_task = asyncio.create_task(call_ocr_service(document_image, document_type))
    face_task = asyncio.create_task(call_face_service(document_image, selfie_image))
    
    # Wait for both to complete
    ocr_result = await ocr_task
    face_result = await face_task
    
    # Validate
    if not ocr_result['success']:
        return {"error": "OCR failed", "details": ocr_result}
    
    if not face_result['match']:
        return {"kyc_result": "REJECTED", "reason": "Face match failed"}
    
    # Combine
    return {
        "kyc_result": "APPROVED",
        "extracted_data": ocr_result['extracted_data'],
        "face_match_score": face_result['similarity'],
        "extracted_id": ocr_result['extracted_data']['id_number'],
        "reference_photo_match": face_result['match']
    }
```

### Interdependencies:

**What OCR output feeds into Face Matcher:**
- None currently (face matcher only needs images)

**What Face Matcher output feeds into OCR:**
- None (OCR is independent)

**Where they connect in final KYC verdict:**
1. OCR extracts: `id_number`, `name`, `dob`, `expiry_date`, `nationality`
2. Face Match returns: `match` (bool), `similarity` (float)
3. **Final KYC verdict:**
   - PASSED if: `ocr_confidence > 0.7 AND face_match == true`
   - REJECTED if: `ocr_confidence < 0.7 OR face_match == false`

---

## 14. Conflicts — Dependency Overlaps and Incompatibilities

### Dependency Comparison

| Dependency | DOC_OCR | FACE_MATCHING | Version Conflict? | Issue |
|------------|---------|---------------|-------------------|-------|
| numpy | ❌ | 1.24.3 | No | Different dependency trees; OCR doesn't specify numpy |
| opencv-python | ❌ | 4.8.1.78 | No | Only face-matching depends; no conflict |
| gradio | 6.9.0 | 4.8.0 | **YES** | Different major versions (6 vs 4) |
| Pillow | ❌ | 10.1.0 | No | Only face-matching depends |
| scipy | ❌ | 1.11.4 | No | Only face-matching depends |
| insightface | ❌ | 0.7.3 | No | Only face-matching depends |
| onnxruntime | ❌ | ≥1.20.0 | No | Only face-matching depends |
| mindee | 4.34.0 | ❌ | No | Only OCR depends |
| python-dotenv | 1.2.2 | ❌ | No | Only OCR depends |
| PyYAML | 6.0.3 | ❌ | No | Only OCR depends |
| loguru | 0.7.3 | ❌ | No | Only OCR depends |
| tenacity | 9.1.4 | ❌ | No | Only OCR depends |

### Major Conflict: Gradio Versions

**Problem:**
- **doc_ocr requires:** `gradio==6.9.0` (latest as of early 2024)
- **face-matching-system has:** `gradio==4.8.0` (older version)

**Impact:**
- Cannot install both versions in same venv
- UI API and component APIs differ between v4 and v6
- Breaking changes to `gr.Image()`, `gr.File()`, event handling, etc.

**Example Breaking Changes:**
```python
# Gradio 4.x
gr.Image(type="pil")  # Works
gr.File(type="filepath")  # Works

# Gradio 6.x
gr.Image(type="pil")  # Still works but more features
gr.File(type="filepath")  # Still works but more features
```

Actually, these are mostly backward compatible, but the core API improvements in v6 offer new capabilities.

**Resolution Options:**

### Option 1: Use Intermediate Gradio Version (Likely Best)
```
Use gradio==5.x or 6.x for both services
- Upgrade face-matching-system to gradio==6.9.0
- Both services use same UI framework
- Single venv possible if other dependencies align
```

### Option 2: Use Separate Virtual Environments
```
doc_ocr/venv/
  └── gradio==6.9.0
  
face-matching-system/venv310/
  └── gradio==4.8.0

Run on separate ports (7860 + 7861)
Orchestrator calls both via HTTP
```

### Option 3: Refactor to REST APIs (Best Long-Term)
```
Replace Gradio with FastAPI:
  - doc_ocr: FastAPI + POST /extract
  - face-matching: FastAPI + POST /compare
  
Then:
  - Single venv possible (no competing frameworks)
  - Better for production (REST > Gradio)
  - Easier orchestration
  - No Gradio UI in backend services (move to gateway)
```

### Other Potential Conflicts:

**numpy version:**
- face-matching: `1.24.3`
- doc_ocr: Not specified (will use latest)
- **Potential issue:** If doc_ocr installs numpy 2.x, face-matching insightface might break (insightface was tested with 1.x)
- **Resolution:** Pin numpy to 1.24.3 in doc_ocr requirements.txt as well

**onnxruntime version:**
- face-matching: `>=1.20.0,<2.0.0`
- Wide version range allows for compatibility
- Unlikely to cause issues

### Shared venv Feasibility:

**Can both services share a single venv?**

**Answer: NOT RECOMMENDED** due to:
1. **Gradio version conflict** (4.8.0 vs 6.9.0) - needs resolution
2. **Different Python versions** (face-matching explicitly in venv310, doc_ocr agnostic) - could use different pythons
3. **Heavy ML models** (insightface ~500MB) loaded at startup - may slow down OCR-only calls
4. **Service independence** - if one crashes, should not crash both

**Recommended:** Keep separate venvs, run on different ports, orchestrate via HTTP.

---

## 15. Suggested Wiring — Orchestration Layer

### Recommended Technology Stack for Orchestrator

```python
# Framework: FastAPI (async, REST, scalable)
# Job Queue: Celery (async tasks, retry logic, monitoring)
# Message Broker: Redis (Celery backing store)
# Logging: ELK Stack or CloudWatch
```

### Orchestration Service: FastAPI Structure

**File: `orchestrator/main.py`**

```python
from fastapi import FastAPI, UploadFile, File, Form
from fastapi.responses import JSONResponse
import aiohttp
import asyncio
from datetime import datetime
import uuid

app = FastAPI(title="KYC Orchestrator")

# Service URLs
OCR_SERVICE_URL = "http://localhost:7860"  # Or actual host
FACE_SERVICE_URL = "http://localhost:7861"  # Or actual host

@app.post("/kyc/verify")
async def verify_kyc(
    document: UploadFile = File(...),
    selfie: UploadFile = File(...),
    document_type: str = Form("passport"),
    similarity_threshold: float = Form(0.65),
    session_id: str = Form(default_factory=lambda: str(uuid.uuid4()))
):
    """
    Complete KYC verification: OCR + Face Matching
    
    Request:
      - document: Image file (JPG/PNG)
      - selfie: Image file (JPG/PNG)
      - document_type: "passport", "driver_license", etc.
      - similarity_threshold: 0.5-0.9 (optional)
      - session_id: Unique request ID (auto-generated)
    
    Response:
      {
        "session_id": "uuid",
        "kyc_result": "APPROVED" | "REJECTED" | "REVIEW_REQUIRED",
        "ocr_data": { ... },
        "face_match_data": { ... },
        "combined_verdict": { ... },
        "processing_time_ms": 4500
      }
    """
    
    start_time = datetime.now()
    
    try:
        # Read files into memory
        doc_bytes = await document.read()
        selfie_bytes = await selfie.read()
        
        # Call services in parallel
        async with aiohttp.ClientSession() as session:
            # Task 1: OCR Service
            async def call_ocr():
                form_data = aiohttp.FormData()
                form_data.add_field('file', doc_bytes, filename='document.jpg')
                form_data.add_field('doc_type', document_type)
                
                async with session.post(
                    f"{OCR_SERVICE_URL}/extract",
                    data=form_data,
                    timeout=90
                ) as resp:
                    return await resp.json()
            
            # Task 2: Face Matching Service
            async def call_face_match():
                form_data = aiohttp.FormData()
                form_data.add_field('document', doc_bytes, filename='doc.jpg')
                form_data.add_field('selfie', selfie_bytes, filename='selfie.jpg')
                form_data.add_field('threshold', str(similarity_threshold))
                
                async with session.post(
                    f"{FACE_SERVICE_URL}/compare",
                    data=form_data,
                    timeout=90
                ) as resp:
                    return await resp.json()
            
            # Execute both tasks concurrently
            ocr_result, face_result = await asyncio.gather(
                call_ocr(),
                call_face_match(),
                return_exceptions=True
            )
        
        # Validate results
        if isinstance(ocr_result, Exception):
            ocr_result = {"success": False, "error": str(ocr_result)}
        if isinstance(face_result, Exception):
            face_result = {"success": False, "error": str(face_result)}
        
        # Combine and determine final verdict
        kyc_verdict = combine_results(
            ocr_result=ocr_result,
            face_result=face_result,
            session_id=session_id
        )
        
        processing_time = (datetime.now() - start_time).total_seconds() * 1000
        
        return {
            "session_id": session_id,
            "kyc_result": kyc_verdict['final_result'],
            "ocr_data": ocr_result.get('extracted_data', {}),
            "face_match_data": {
                "similarity": face_result.get('similarity'),
                "match": face_result.get('match'),
                "document_face_detected": face_result.get('document_face_detected'),
                "selfie_face_detected": face_result.get('selfie_face_detected')
            },
            "combined_verdict": kyc_verdict,
            "processing_time_ms": processing_time
        }
    
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={
                "session_id": session_id,
                "error": str(e),
                "kyc_result": "ERROR"
            }
        )


def combine_results(ocr_result, face_result, session_id):
    """
    Combine OCR and face match results into single KYC verdict
    """
    
    ocr_success = ocr_result.get('success', False)
    ocr_confidence = ocr_result.get('confidence', 0)
    extracted_data = ocr_result.get('extracted_data', {})
    
    face_match = face_result.get('match', False)
    face_similarity = face_result.get('similarity', 0)
    
    # Determine final verdict
    if not ocr_success:
        final_result = "ERROR"
        reason = "OCR extraction failed"
    elif ocr_confidence < 0.6:
        final_result = "REVIEW_REQUIRED"
        reason = f"Low OCR confidence: {ocr_confidence:.0%}"
    elif face_match is False:
        final_result = "REJECTED"
        reason = f"Face match failed (similarity: {face_similarity:.1%})"
    elif ocr_confidence >= 0.7 and face_match is True:
        final_result = "APPROVED"
        reason = f"All checks passed (OCR: {ocr_confidence:.0%}, Face: {face_similarity:.1%})"
    else:
        final_result = "REVIEW_REQUIRED"
        reason = "Borderline confidence levels"
    
    return {
        "final_result": final_result,
        "reason": reason,
        "source_document_type": extracted_data.get('document_type', 'unknown'),
        "extracted_id": extracted_data.get('id_number', 'N/A'),
        "ocr_confidence": ocr_confidence,
        "face_similarity": face_similarity,
        "checks": {
            "ocr_extraction": "PASSED" if ocr_success and ocr_confidence >= 0.7 else "FAILED",
            "face_matching": "PASSED" if face_match else "FAILED",
            "data_validation": "PASSED" if ocr_success else "FAILED"
        },
        "timestamp": datetime.now().isoformat(),
        "session_id": session_id
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

### Service Endpoints to Expose

**OCR Service Needs HTTP Wrapper:**

Current state: Gradio UI only (no REST API)

**Needed:**
```
POST /extract
  Input: 
    - file: Binary file upload
    - doc_type: Form parameter
  Output:
    {
      "success": bool,
      "extracted_data": {...},
      "confidence": float,
      "error": str (if failed)
    }
```

**Face Service Needs HTTP Wrapper:**

Current state: Gradio UI only (no REST API)

**Needed:**
```
POST /compare
  Input:
    - document: Binary image upload
    - selfie: Binary image upload
    - threshold: Form parameter (float)
  Output:
    {
      "match": bool,
      "similarity": float,
      "document_face_detected": bool,
      "selfie_face_detected": bool,
      "error": str (if failed)
    }
```

### Call Order and Timing

**Recommended: Parallel Execution**

```
T=0ms:
  Orchestrator receives request
  ├─ Reads document image bytes
  ├─ Reads selfie image bytes
  └─ Spawns two concurrent tasks

T=0ms-2500ms: Task A (OCR)
  ├─ Send document to OCR service
  ├─ Mindee API call (~500ms network)
  ├─ Mindee processes (~1500ms)
  ├─ Return extracted data
  └─ Returns at ~2000ms

T=0ms-1500ms: Task B (Face Match)
  ├─ Send images to Face matcher
  ├─ Load InsightFace model (cached)
  ├─ Detect faces (~300ms)
  ├─ Generate embeddings (~200ms)
  ├─ Compare embeddings (~10ms)
  └─ Returns at ~1000ms

T=2500ms: Both complete, combine results
T=2600ms: Return unified KYC result to client

TOTAL TIME: ~2.5-3 seconds (depends on network/Mindee latency)
```

### Caching Suggestions

**For Performance:**

1. **Mindee Model Cache:** Already handled by Mindee SDK (in memory)
2. **InsightFace Model Cache:** Already downloaded to `~/.insightface/models/`
3. **Request Caching:** Cache OCR results by document hash (SHA256)
   ```python
   doc_hash = hashlib.sha256(doc_bytes).hexdigest()
   cache_key = f"ocr:{doc_hash}"
   # Check cache before calling OCR service
   ```
4. **Session Caching:** Keep processed images in memory for 5 minutes
   ```python
   session_cache = {}
   # session_cache[session_id] = {
   #   "document_image": bytes,
   #   "extracted_data": dict,
   #   "timestamp": datetime
   # }
   ```

### Error Handling and Retry Logic

```python
async def call_ocr_with_retry(doc_bytes, doc_type, max_retries=3):
    """Call OCR with exponential backoff retry"""
    for attempt in range(max_retries):
        try:
            result = await call_ocr_service(doc_bytes, doc_type)
            return result
        except asyncio.TimeoutError:
            if attempt < max_retries - 1:
                await asyncio.sleep(2 ** attempt)  # 1s, 2s, 4s
            else:
                return {"success": False, "error": "OCR timeout after retries"}
        except Exception as e:
            if attempt < max_retries - 1:
                await asyncio.sleep(2 ** attempt)
            else:
                return {"success": False, "error": str(e)}

    return {"success": False, "error": "Unknown error"}
```

### Audit Trail / Logging

```python
# Log every request and result
import logging

logger = logging.getLogger("kyc_orchestrator")

logger.info(
    f"KYC Request: session_id={session_id}, doc_type={document_type}",
    extra={
        "session_id": session_id,
        "document_type": document_type,
        "request_time": datetime.now().isoformat()
    }
)

logger.info(
    f"KYC Result: session_id={session_id}, verdict={final_result}",
    extra={
        "session_id": session_id,
        "final_result": final_result,
        "ocr_confidence": ocr_confidence,
        "face_similarity": face_similarity,
        "processing_time_ms": processing_time,
        "result_time": datetime.now().isoformat()
    }
)
```

### Docker Deployment Suggestion

```dockerfile
# orchestrator/Dockerfile
FROM python:3.10-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py .

ENV OCR_SERVICE_URL=http://doc_ocr:7860
ENV FACE_SERVICE_URL=http://face_matching:7861

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

```yaml
# docker-compose.yml
version: '3.8'

services:
  doc_ocr:
    build: ./doc_ocr
    ports:
      - "7860:7860"
    environment:
      MINDEE_V2_API_KEY: ${MINDEE_API_KEY}
      MINDEE_MODEL_ID_PASSPORT: ${PASSPORT_MODEL_ID}
      MINDEE_MODEL_ID_DRIVER_LICENSE: ${DRIVER_LICENSE_MODEL_ID}
    
  face_matching:
    build: ./face_matching_system
    ports:
      - "7861:7860"
    environment:
      - INSIGHTFACE_MODEL=buffalo_l
    
  orchestrator:
    build: ./orchestrator
    ports:
      - "8000:8000"
    depends_on:
      - doc_ocr
      - face_matching
    environment:
      OCR_SERVICE_URL: http://doc_ocr:7860
      FACE_SERVICE_URL: http://face_matching:7861
```

### Summary: Suggested Orchestration Approach

| Aspect | Recommendation |
|--------|-----------------|
| **Framework** | FastAPI (async, REST) |
| **Concurrency** | asyncio + aiohttp (parallel tasks) |
| **Entry Point** | `POST /kyc/verify` endpoint |
| **Execution** | Tasks 1 & 2 run in parallel (asyncio.gather) |
| **Services** | Call OCR + Face Match simultaneously |
| **Timeout** | 90 seconds per service |
| **Retry** | Exponential backoff (3 attempts) |
| **Result Combination** | Deterministic logic in combine_results() |
| **Logging** | Structured logging with session IDs |
| **Deployment** | Docker Compose (3 containers) |
| **Communication** | HTTP POST calls (aiohttp) |

---

# APPENDIX A: Data Flow Diagrams

## OCR Service Data Flow

```
User uploads document (JPG/PNG)
  ↓
Gradio receives file → temp file path
  ↓
KYCApp.process_document(file_path, doc_type)
  ↓
DocumentParser.parse(file_path, doc_type)
  ↓ 
MindeeClient.parse_document(file_path, doc_type)
  ├─ Normalize doc_type
  ├─ Get model ID from env var
  ├─ Create Mindee API request
  ├─ Send to Mindee V2 API (remote)
  └─ Get inference response
      ↓
MindeeClient._format_response()
  ├─ Extract result fields
  ├─ Calculate confidence
  ├─ Extract OCR text
  └─ Return formatted dict
      ↓
DataCleaner.clean()
  ├─ Standardize field names
  ├─ Apply field-specific cleaning
  └─ Return cleaned dict
      ↓
DataCleaner.validate()
  └─ Check for required fields, issues
      ↓
Save to JSON file (data/output/)
  ↓
Format for display
  ├─ Text output (formatted string)
  └─ JSON output (dict)
      ↓
Gradio returns to UI
  └─ Display in textbox + JSON panel
```

## Face Matching Data Flow

```
User uploads document image + selfie image
  ↓
Gradio receives 2 files (PIL Images)
  ↓
[On document upload change]
process_document_image(document)
  ├─ Convert PIL → BGR numpy array
  ├─ Preprocess (resize if needed)
  ├─ Draw face boxes
  ├─ Convert back to RGB
  └─ Return (display_image, status_msg)
      ↓
Gradio displays in document_input + status
  ↓
[On selfie upload change]
process_selfie(selfie)
  ├─ Convert PIL → BGR numpy array
  ├─ Preprocess
  ├─ Draw face boxes
  ├─ Convert back to RGB
  └─ Return (display_image, status_msg)
      ↓
Gradio displays in selfie_input + status
  ↓
[On compare button click]
compare_faces(document, selfie, threshold)
  ├─ Validate both images exist
  ├─ Convert to BGR numpy arrays
  ├─ Preprocess both
  ├─ Call face_matcher.match_document_and_selfie()
  │   ├─ extract_face_embedding(doc_image)
  │   │   └─ self.app.get(image) [InsightFace]
  │   │       └─ Detect + embed
  │   ├─ extract_face_embedding(selfie_image)
  │   │   └─ self.app.get(image) [InsightFace]
  │   │       └─ Detect + embed
  │   ├─ compare_faces(embedding1, embedding2)
  │   │   └─ Cosine similarity
  │   └─ Return result dict
  ├─ Create visualization
  │   └─ image_processor.draw_comparison()
  │       └─ Side-by-side with labels
  ├─ Save comparison image to outputs/
  └─ Return (comparison_image (RGB), result_message)
      ↓
Gradio displays comparison + message
```

---

# APPENDIX B: Environment Setup Checklist

## For OCR Service (doc_ocr)

```
☐ Create virtual environment: python -m venv venv
☐ Activate venv
☐ pip install -r requirements.txt
☐ Create .env file with:
    - MINDEE_V2_API_KEY=<your-api-key>
    - MINDEE_MODEL_ID_PASSPORT=<passport-model-id>
    - MINDEE_MODEL_ID_DRIVER_LICENSE=<driver-license-model-id>
    - MINDEE_MODEL_ID_ID_CARD=<id-card-model-id>
    - MINDEE_MODEL_ID_INVOICE=<invoice-model-id>
    - MINDEE_MODEL_ID_RECEIPT=<receipt-model-id>
☐ Create config/config.yaml (or use default)
☐ Create data/input/ and data/output/ directories
☐ Create logs/ directory
☐ Test: python -c "from src.mindee_client import MindeeClient; print('✓ Mindee client imports successfully')"
☐ Run: python main.py
☐ Verify: Open http://localhost:7860 in browser
```

## For Face Matching Service (face-matching-system)

```
☐ Activate venv310: .\venv310\Scripts\activate.bat (Windows)
☐ Verify packages: pip list | grep insightface (check if already installed)
☐ Create outputs/ directory
☐ (Optional) Update config.py if changing model or thresholds
☐ Test: python -c "from utils.face_matcher import FaceMatcher; print('✓ FaceMatcher imports successfully')"
☐ First run: python app.py (will download model if not cached)
☐ Verify: Open http://127.0.0.1:7860 in browser
☐ Note: InsightFace models cached in ~/.insightface/models/ (~500 MB)
```

## For Orchestrator (Recommended Addition)

```
☐ Create orchestrator/ directory
☐ Create venv: python -m venv venv
☐ Activate venv
☐ pip install fastapi uvicorn aiohttp
☐ Create main.py with orchestration code
☐ Update OCR_SERVICE_URL and FACE_SERVICE_URL endpoints
☐ Run: uvicorn main:app --host 0.0.0.0 --port 8000
☐ Verify: curl -X POST http://localhost:8000/kyc/verify \
    -F "document=@test.jpg" \
    -F "selfie=@selfie.jpg" \
    -F "document_type=passport"
```

---

# APPENDIX C: API Contract (for REST Wrappers)

These are the REST endpoints that should be created to wrap the existing Gradio interfaces for orchestration.

## OCR Service REST Wrapper

**Endpoint: `POST /extract`**

**Request:**
```
Content-Type: multipart/form-data

{
  "file": <binary file>,
  "doc_type": "passport" | "driver_license" | "id_card" | "invoice" | "receipt"
}
```

**Response (Success 200):**
```json
{
  "success": true,
  "document_type": "passport",
  "extracted_data": {
    "id_number": "123456789",
    "surname": "Smith",
    "given_names": "John",
    "date_of_birth": "1990-05-15",
    "date_of_expiry": "2032-05-14",
    "nationality": "GB"
  },
  "validation": {
    "is_valid": true,
    "issues": []
  },
  "confidence": 0.92,
  "ocr_text": "[raw text]",
  "processing_time_ms": 2450
}
```

**Response (Failure 200 or 400):**
```json
{
  "success": false,
  "error": "Mindee API error: Invalid API key",
  "document_type": "passport",
  "extracted_data": {},
  "confidence": 0.0
}
```

---

## Face Matching Service REST Wrapper

**Endpoint: `POST /compare`**

**Request:**
```
Content-Type: multipart/form-data

{
  "document": <binary image>,
  "selfie": <binary image>,
  "threshold": 0.65  (optional, default 0.65)
}
```

**Response (Success 200):**
```json
{
  "match": true,
  "similarity": 0.8245,
  "document_face_detected": true,
  "selfie_face_detected": true,
  "confidence_level": "Very High",
  "message": "✅ Match successful! Similarity: 82.45%",
  "processing_time_ms": 1250
}
```

**Response (Failure 200 or 400):**
```json
{
  "match": false,
  "similarity": 0.0,
  "document_face_detected": false,
  "selfie_face_detected": true,
  "message": "No face detected in document image",
  "error": "Face detection failed for document"
}
```

---

# APPENDIX D: Known Limitations & Future Considerations

1. **No built-in authentication** - Add JWT or API key validation at orchestrator layer
2. **No rate limiting** - Add rate limits to prevent abuse (e.g., 100 requests/hour per client)
3. **No persistent storage** - Add database for audit trail and historical results
4. **No multi-page handling** - OCR supports multi-page PDFs but returns consolidated data; may need per-page results
5. **Single face assumption** - Face matcher always uses largest detected face; could support multiple faces
6. **No face liveness detection** - Cannot detect spoofed/screenshot images; consider adding liveness check
7. **Gradio v4/v6 conflict** - Upgrade face-matching to latest Gradio or use FastAPI wrapper
8. **No load balancing** - Orchestrator doesn't distribute load across multiple service instances
9. **Synchronous Gradio** - Gradio services block on long API calls; consider async wrappers
10. **No caching** - Multiple identical requests hit APIs every time; implement request caching

