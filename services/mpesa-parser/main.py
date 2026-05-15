from __future__ import annotations

from fastapi import FastAPI, File, Form, UploadFile

from matcher import compare_statement_details
from parser import parse_mpesa_statement
from schemas import MpesaParseResponse


app = FastAPI(title="M-Pesa Statement Parser", version="1.0.0")


def failure_response(error: str) -> MpesaParseResponse:
    return MpesaParseResponse(
        success=False,
        error=error,
        extracted_name=None,
        extracted_phone=None,
        name_match=False,
        phone_match=False,
        both_match=False,
    )


@app.post("/mpesa/parse", response_model=MpesaParseResponse, response_model_exclude_none=True)
async def parse_mpesa(
    statement: UploadFile = File(...),
    expected_name: str = Form(...),
    expected_phone: str = Form(...),
) -> MpesaParseResponse:
    filename = statement.filename or ""
    content_type = statement.content_type or ""
    if not filename.lower().endswith(".pdf") and content_type != "application/pdf":
        return failure_response("Statement must be a PDF file.")

    pdf_bytes = await statement.read()
    if not pdf_bytes:
        return failure_response("Uploaded statement is empty.")

    try:
        extracted_name, extracted_phone = parse_mpesa_statement(pdf_bytes)
    except Exception as exc:
        return failure_response(f"Failed to parse statement: {exc}")

    if not extracted_name and not extracted_phone:
        return failure_response("Could not extract account name or phone number from the statement.")

    match_result = compare_statement_details(
        extracted_name=extracted_name,
        extracted_phone=extracted_phone,
        expected_name=expected_name,
        expected_phone=expected_phone,
    )

    return MpesaParseResponse(
        success=True,
        extracted_name=match_result["extracted_name"],
        extracted_phone=match_result["extracted_phone"],
        name_match=match_result["name_match"],
        phone_match=match_result["phone_match"],
        name_similarity=match_result["name_similarity"],
        both_match=match_result["both_match"],
        confidence=match_result["confidence"],
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8003, reload=False)
