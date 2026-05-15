from fastapi import FastAPI, File, UploadFile, Form, HTTPException
from pathlib import Path
import shutil
import os
import uuid
import sys

# Add parent to path to import src
sys.path.insert(0, str(Path(__file__).parent))

from src.document_parser import DocumentParser
from src.mindee_client import MindeeClient
from src.data_cleaner import DataCleaner
from src.utils import load_config, load_env

app = FastAPI(title="KYC OCR API")

config = load_config()
env_vars = load_env()
mindee_client = MindeeClient(api_key=env_vars.get("MINDEE_V2_API_KEY"), config=config, env_vars=env_vars)
parser = DocumentParser(mindee_client=mindee_client)
cleaner = DataCleaner()

@app.post("/extract")
async def extract_document(
    file: UploadFile = File(...),
    doc_type: str = Form(...)
):
    original_name = file.filename or "document"
    suffix = Path(original_name).suffix or ".jpg"
    temp_path = Path(f"temp_{uuid.uuid4()}{suffix}")
    try:
        with temp_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        result = parser.parse(str(temp_path), doc_type=doc_type)
        if not result.get("success"):
            return {"success": False, "error": result.get("error")}
            
        cleaned_fields = cleaner.clean(result.get("fields", {}))
        
        return {
            "success": True,
            "document_type": result.get("document_type", doc_type),
            "extracted_data": cleaned_fields,
            "confidence": result.get("confidence", 0.0),
        }
    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        if temp_path.exists():
            try:
                os.remove(temp_path)
            except PermissionError:
                # Mindee SDK/file handlers can briefly hold file locks on Windows.
                pass

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
