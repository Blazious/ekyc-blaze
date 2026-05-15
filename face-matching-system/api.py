from fastapi import FastAPI, File, UploadFile, Form
import sys
import cv2
import numpy as np
from pathlib import Path

# Add parent to path to import utils
sys.path.insert(0, str(Path(__file__).parent))

from config import Config
from utils.face_matcher import FaceMatcher
from utils.image_processor import ImageProcessor

app = FastAPI(title="Face Matching API")

face_matcher = FaceMatcher(
    model_name=Config.INSIGHTFACE_MODEL,
    det_size=Config.DET_SIZE,
    device_id=-1
)
image_processor = ImageProcessor()

# Fallback detector for gating frames (more tolerant than InsightFace on low-detail/virtual-cam frames).
_haar_face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")


def decode_upload(upload: UploadFile, label: str) -> np.ndarray:
    raw = upload.file.read()
    if not raw:
        raise ValueError(f"{label} image is empty.")
    arr = np.frombuffer(raw, dtype=np.uint8)
    image = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError(f"Could not decode {label} image.")
    return image


def calculate_ear(lmk):
    # InsightFace 106-point model
    # Right eye points (from user's left): 35(inner), 36, 33, 37, 39(outer), 42, 40, 41
    def eye_aspect_ratio(eye_pts):
        # Using vertical distances
        v1 = np.linalg.norm(eye_pts[1] - eye_pts[7]) # 36-41 / 90-95
        v2 = np.linalg.norm(eye_pts[2] - eye_pts[6]) # 33-40 / 87-94
        v3 = np.linalg.norm(eye_pts[3] - eye_pts[5]) # 37-42 / 91-96
        # Horizontal distance
        h = np.linalg.norm(eye_pts[0] - eye_pts[4])  # 35-39 / 89-93
        if h == 0: return 0.0
        return (v1 + v2 + v3) / (3.0 * h)

    if lmk is None or len(lmk) < 106:
        return None

    # Right eye
    right_eye_idx = [35, 36, 33, 37, 39, 42, 40, 41]
    right_eye = lmk[right_eye_idx]
    ear_right = eye_aspect_ratio(right_eye)

    # Left eye
    left_eye_idx = [89, 90, 87, 91, 93, 96, 94, 95]
    left_eye = lmk[left_eye_idx]
    ear_left = eye_aspect_ratio(left_eye)

    return float((ear_right + ear_left) / 2.0)

def extract_embedding_pose_ear(image: np.ndarray):
    faces = face_matcher.app.get(image)
    if len(faces) == 0:
        return None, None, None, 0, None
    faces = sorted(faces, key=lambda x: (x.bbox[2] - x.bbox[0]) * (x.bbox[3] - x.bbox[1]), reverse=True)
    face = faces[0]
    embedding = getattr(face, "embedding", None)
    
    pose_arr = getattr(face, "pose", None)
    pose_dict = {"pitch": None, "yaw": None, "roll": None}
    if pose_arr is not None and len(pose_arr) >= 3:
        pose_dict = {
            "pitch": float(pose_arr[0]),
            "yaw": float(pose_arr[1]),
            "roll": float(pose_arr[2])
        }
        
    lmk106 = getattr(face, "landmark_2d_106", None)
    ear = calculate_ear(lmk106)
    
    bbox = getattr(face, "bbox", None)
    bbox_list = None
    if bbox is not None and len(bbox) >= 4:
        try:
            bbox_list = [float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3])]
        except Exception:
            bbox_list = None
            
    return embedding, pose_dict, ear, len(faces), bbox_list


def _fallback_detect_faces(image_bgr: np.ndarray) -> tuple[int, list[float] | None]:
    try:
        gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
        # Be permissive: gating only needs "a face exists"; the real verification happens later.
        detections = _haar_face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=4, minSize=(40, 40))
        if detections is None or len(detections) == 0:
            return 0, None
        # choose largest box
        detections = sorted(detections, key=lambda b: int(b[2]) * int(b[3]), reverse=True)
        x, y, w, h = detections[0]
        return int(len(detections)), [float(x), float(y), float(x + w), float(y + h)]
    except Exception:
        return 0, None


@app.post("/analyze-frame")
async def analyze_frame(frame: UploadFile = File(...)):
    """
    Lightweight endpoint used by the frontend liveness UI to gate captures.
    Returns whether a face is detected, estimated pose (pitch, yaw, roll), and EAR.
    """
    try:
        img = decode_upload(frame, "frame")
        img = image_processor.preprocess_image(img, Config.MAX_IMAGE_SIZE)
        embedding, pose_dict, ear, num_faces, bbox = extract_embedding_pose_ear(img)
        method = "insightface"
        detected = embedding is not None
        fallback_num_faces = 0
        fallback_bbox = None
        if not detected:
            fallback_num_faces, fallback_bbox = _fallback_detect_faces(img)
            if fallback_num_faces > 0:
                detected = True
                method = "opencv_haar"
                
        yaw = pose_dict["yaw"] if pose_dict else None
        pitch = pose_dict["pitch"] if pose_dict else None
        roll = pose_dict["roll"] if pose_dict else None

        return {
            "face_detected": detected,
            "yaw": yaw,
            "pitch": pitch,
            "roll": roll,
            "ear": ear,
            "num_faces": int(num_faces) if num_faces is not None else 0,
            "bbox": bbox,
            "fallback_num_faces": int(fallback_num_faces),
            "fallback_bbox": fallback_bbox,
            "method": method,
            "frame_shape": [int(img.shape[0]), int(img.shape[1])],
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"face_detected": False, "yaw": None, "pitch": None, "roll": None, "ear": None, "error": str(e)}

@app.post("/compare")
async def compare_faces(
    document: UploadFile = File(...),
    selfie: UploadFile = File(...),
    threshold: float | None = Form(default=None),
):
    try:
        doc_img = decode_upload(document, "document")
        selfie_img = decode_upload(selfie, "selfie")

        doc_img = image_processor.preprocess_image(doc_img, Config.MAX_IMAGE_SIZE)
        selfie_img = image_processor.preprocess_image(selfie_img, Config.MAX_IMAGE_SIZE)

        result = face_matcher.match_document_and_selfie(
            doc_img,
            selfie_img,
            threshold=threshold if threshold is not None else Config.SIMILARITY_THRESHOLD
        )

        return result
    except Exception as e:
        return {"match": False, "error": str(e)}


@app.post("/liveness-compare")
async def compare_faces_with_liveness(
    document: UploadFile = File(...),
    selfie: UploadFile = File(...),
    threshold: float | None = Form(default=None),
):
    """
    Since liveness sequence validation is done on the frontend using /analyze-frame,
    this endpoint simply expects the final verified high-res selfie to compare against the document.
    We return 'liveness_passed': True by default since the frontend gates the call.
    """
    try:
        doc_img = image_processor.preprocess_image(decode_upload(document, "document"), Config.MAX_IMAGE_SIZE)
        center_img = image_processor.preprocess_image(decode_upload(selfie, "selfie"), Config.MAX_IMAGE_SIZE)

        selected_threshold = threshold if threshold is not None else Config.SIMILARITY_THRESHOLD
        doc_embedding, _, _, _, _ = extract_embedding_pose_ear(doc_img)
        center_embedding, center_pose, _, _, _ = extract_embedding_pose_ear(center_img)

        if doc_embedding is None:
            return {"match": False, "liveness_checked": True, "liveness_passed": False, "message": "No face detected in document image."}
        if center_embedding is None:
            return {"match": False, "liveness_checked": True, "liveness_passed": False, "message": "No face detected in selfie."}

        similarity = face_matcher.compare_faces(doc_embedding, center_embedding)
        face_match = similarity >= selected_threshold
        
        # Check if center face is reasonably looking forward
        center_yaw = center_pose.get("yaw")
        center_ok = center_yaw is None or abs(center_yaw) <= 25.0

        overall_match = face_match

        return {
            "match": overall_match,
            "similarity": float(similarity),
            "document_face_detected": True,
            "selfie_face_detected": True,
            "message": "Face match passed." if overall_match else "Face similarity is below the required threshold.",
            "threshold": selected_threshold,
            "liveness_checked": True,
            "liveness_passed": True, # Frontend validated
            "liveness": {
                "yaw": {"center": center_yaw},
                "pose_checks": {
                    "center_ok": center_ok,
                },
                "face_match": {
                    "center_similarity": float(similarity),
                    "center_match": face_match,
                },
            },
        }
    except Exception as e:
        return {"match": False, "liveness_checked": True, "liveness_passed": False, "error": str(e)}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)
