from __future__ import annotations

import os
import sys
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, UploadFile, status
from fastapi.concurrency import run_in_threadpool


REPO_ROOT = Path(__file__).resolve().parents[2]
FACE_MATCH_DIR = REPO_ROOT / "face-matching-system"
if str(FACE_MATCH_DIR) not in sys.path:
    sys.path.insert(0, str(FACE_MATCH_DIR))

FACE_IMPORT_ERROR: Exception | None = None
try:
    from utils.face_matcher import FaceMatcher
    from utils.image_processor import ImageProcessor
except Exception as exc:  # pragma: no cover - depends on local runtime deps
    FACE_IMPORT_ERROR = exc
    FaceMatcher = None
    ImageProcessor = None


DEFAULT_MODEL_NAME = os.getenv("FACE_MATCH_MODEL", "buffalo_l")
DEFAULT_DEVICE_ID = int(os.getenv("FACE_MATCH_DEVICE_ID", "-1"))
DEFAULT_DET_WIDTH = int(os.getenv("FACE_MATCH_DET_WIDTH", "640"))
DEFAULT_DET_HEIGHT = int(os.getenv("FACE_MATCH_DET_HEIGHT", "640"))
DEFAULT_THRESHOLD = float(os.getenv("FACE_MATCH_THRESHOLD", "0.65"))
DEFAULT_MAX_IMAGE_SIZE = int(os.getenv("FACE_MATCH_MAX_IMAGE_SIZE", "1024"))


class FaceComparisonService:
    def __init__(self) -> None:
        if FACE_IMPORT_ERROR is not None or FaceMatcher is None or ImageProcessor is None:
            raise RuntimeError(
                "Face comparison dependencies are not available. "
                "Install services/face-compare/requirements.txt before starting this service."
            ) from FACE_IMPORT_ERROR

        self.default_threshold = DEFAULT_THRESHOLD
        self.max_image_size = DEFAULT_MAX_IMAGE_SIZE
        self.image_processor = ImageProcessor()
        self.face_matcher = FaceMatcher(
            model_name=DEFAULT_MODEL_NAME,
            det_size=(DEFAULT_DET_WIDTH, DEFAULT_DET_HEIGHT),
            device_id=DEFAULT_DEVICE_ID,
        )

    @staticmethod
    def _decode_image(file_bytes: bytes, field_name: str) -> np.ndarray:
        array = np.frombuffer(file_bytes, dtype=np.uint8)
        image = cv2.imdecode(array, cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError(f"Could not decode {field_name} as an image.")
        return image

    def compare(
        self,
        *,
        document_bytes: bytes,
        selfie_bytes: bytes,
        threshold: float | None,
    ) -> dict[str, object]:
        selected_threshold = threshold if threshold is not None else self.default_threshold
        document_image = self._decode_image(document_bytes, "document")
        selfie_image = self._decode_image(selfie_bytes, "selfie")

        document_image = self.image_processor.preprocess_image(document_image, self.max_image_size)
        selfie_image = self.image_processor.preprocess_image(selfie_image, self.max_image_size)

        result = self.face_matcher.match_document_and_selfie(
            document_image,
            selfie_image,
            threshold=selected_threshold,
        )

        return {
            "match": bool(result.get("match", False)),
            "similarity": float(result.get("similarity", 0.0) or 0.0),
            "document_face_detected": bool(result.get("document_face_detected", False)),
            "selfie_face_detected": bool(result.get("selfie_face_detected", False)),
            "message": str(result.get("message", "Face comparison completed.")),
            "threshold": selected_threshold,
        }

    def _extract_face_details(self, image: np.ndarray) -> tuple[np.ndarray | None, float | None]:
        faces = self.face_matcher.app.get(image)
        if len(faces) == 0:
            return None, None
        faces = sorted(faces, key=lambda x: (x.bbox[2] - x.bbox[0]) * (x.bbox[3] - x.bbox[1]), reverse=True)
        selected = faces[0]
        embedding = getattr(selected, "embedding", None)
        pose = getattr(selected, "pose", None)
        yaw: float | None = None
        if pose is not None and len(pose) >= 2:
            try:
                yaw = float(pose[1])
            except Exception:
                yaw = None
        return embedding, yaw

    def analyze_frame(self, *, frame_bytes: bytes) -> dict[str, object]:
        frame = self._decode_image(frame_bytes, "frame")
        embedding, yaw = self._extract_face_details(frame)
        return {
            "face_detected": embedding is not None,
            "yaw": yaw,
        }

    def compare_with_liveness(
        self,
        *,
        document_bytes: bytes,
        selfie_bytes: bytes,
        selfie_left_bytes: bytes,
        selfie_right_bytes: bytes,
        threshold: float | None,
    ) -> dict[str, object]:
        selected_threshold = threshold if threshold is not None else self.default_threshold
        document_image = self._decode_image(document_bytes, "document")
        selfie_image = self._decode_image(selfie_bytes, "selfie")
        selfie_left_image = self._decode_image(selfie_left_bytes, "selfie_left")
        selfie_right_image = self._decode_image(selfie_right_bytes, "selfie_right")

        document_image = self.image_processor.preprocess_image(document_image, self.max_image_size)
        selfie_image = self.image_processor.preprocess_image(selfie_image, self.max_image_size)
        selfie_left_image = self.image_processor.preprocess_image(selfie_left_image, self.max_image_size)
        selfie_right_image = self.image_processor.preprocess_image(selfie_right_image, self.max_image_size)

        doc_embedding, _ = self._extract_face_details(document_image)
        selfie_embedding, center_yaw = self._extract_face_details(selfie_image)
        left_embedding, left_yaw = self._extract_face_details(selfie_left_image)
        right_embedding, right_yaw = self._extract_face_details(selfie_right_image)

        if doc_embedding is None:
            return {"match": False, "liveness_checked": True, "liveness_passed": False, "message": "No face detected in document image."}
        if selfie_embedding is None:
            return {"match": False, "liveness_checked": True, "liveness_passed": False, "message": "No face detected in centre selfie."}
        if left_embedding is None or right_embedding is None:
            return {"match": False, "liveness_checked": True, "liveness_passed": False, "message": "No face detected in one or more liveness selfies."}

        similarity_center = self.face_matcher.compare_faces(doc_embedding, selfie_embedding)
        similarity_left = self.face_matcher.compare_faces(doc_embedding, left_embedding)
        similarity_right = self.face_matcher.compare_faces(doc_embedding, right_embedding)

        match_center = similarity_center >= selected_threshold
        match_left = similarity_left >= selected_threshold
        match_right = similarity_right >= selected_threshold
        match = match_center and match_left and match_right

        angle_gap = abs((left_yaw or 0.0) - (right_yaw or 0.0))
        center_ok = center_yaw is None or abs(center_yaw) <= 20.0
        opposite_sides = False
        if left_yaw is not None and right_yaw is not None:
            opposite_sides = left_yaw * right_yaw < 0
        turned_enough = angle_gap >= 20.0
        liveness_passed = center_ok and opposite_sides and turned_enough

        message = (
            "Face match and liveness check passed."
            if match and liveness_passed
            else "Face or liveness verification failed. Ensure left and right turns are visible."
        )

        return {
            "match": match,
            "similarity": float(min(similarity_center, similarity_left, similarity_right)),
            "document_face_detected": True,
            "selfie_face_detected": True,
            "message": message,
            "threshold": selected_threshold,
            "liveness_checked": True,
            "liveness_passed": liveness_passed,
            "liveness": {
                "yaw": {
                    "center": center_yaw,
                    "left": left_yaw,
                    "right": right_yaw,
                },
                "pose_checks": {
                    "center_ok": center_ok,
                    "opposite_sides": opposite_sides,
                    "turned_enough": turned_enough,
                    "angle_gap": angle_gap,
                },
                "face_match": {
                    "center_similarity": float(similarity_center),
                    "left_similarity": float(similarity_left),
                    "right_similarity": float(similarity_right),
                    "center_match": match_center,
                    "left_match": match_left,
                    "right_match": match_right,
                },
            },
        }


@lru_cache(maxsize=1)
def get_service() -> FaceComparisonService:
    return FaceComparisonService()


app = FastAPI(title="Face Comparison API", version="1.0.0")


@app.get("/health")
async def health() -> dict[str, str]:
    get_service()
    return {"status": "ok"}


@app.post("/compare")
async def compare_faces(
    document: UploadFile = File(...),
    selfie: UploadFile = File(...),
    threshold: float | None = Form(default=None),
) -> dict[str, object]:
    document_bytes = await document.read()
    selfie_bytes = await selfie.read()
    if not document_bytes or not selfie_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Both document and selfie images are required.",
        )

    try:
        return await run_in_threadpool(
            get_service().compare,
            document_bytes=document_bytes,
            selfie_bytes=selfie_bytes,
            threshold=threshold,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@app.post("/liveness-compare")
async def compare_faces_with_liveness(
    document: UploadFile = File(...),
    selfie: UploadFile = File(...),
    selfie_left: UploadFile = File(...),
    selfie_right: UploadFile = File(...),
    threshold: float | None = Form(default=None),
) -> dict[str, object]:
    document_bytes = await document.read()
    selfie_bytes = await selfie.read()
    selfie_left_bytes = await selfie_left.read()
    selfie_right_bytes = await selfie_right.read()
    if not document_bytes or not selfie_bytes or not selfie_left_bytes or not selfie_right_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Document, centre selfie, left selfie, and right selfie images are required.",
        )

    try:
        return await run_in_threadpool(
            get_service().compare_with_liveness,
            document_bytes=document_bytes,
            selfie_bytes=selfie_bytes,
            selfie_left_bytes=selfie_left_bytes,
            selfie_right_bytes=selfie_right_bytes,
            threshold=threshold,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@app.post("/analyze-frame")
async def analyze_frame(frame: UploadFile = File(...)) -> dict[str, object]:
    frame_bytes = await frame.read()
    if not frame_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Frame image is required.")

    try:
        return await run_in_threadpool(get_service().analyze_frame, frame_bytes=frame_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8002, reload=False)
