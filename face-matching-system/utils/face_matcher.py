
import cv2
import numpy as np
from insightface.app import FaceAnalysis
from typing import List, Dict, Tuple, Optional
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class FaceMatcher:
    def __init__(self, model_name='buffalo_l', det_size=(640, 640), device_id=0):
        """
        Initialize InsightFace face analysis app
        
        Args:
            model_name: InsightFace model name (buffalo_l, antelopev2, etc.)
            det_size: Detection size tuple (width, height)
            device_id: GPU device ID (-1 for CPU, 0+ for GPU)
        """
        self.model_name = model_name
        self.det_size = det_size
        
        # Initialize face analysis
        try:
            self.app = FaceAnalysis(name=model_name)
            self.app.prepare(ctx_id=device_id, det_size=det_size)
            logger.info(f"FaceMatcher initialized with model: {model_name} on device: {device_id}")
        except Exception as e:
            logger.error(f"Failed to initialize FaceMatcher: {e}")
            raise
    
    def extract_face_embedding(self, image: np.ndarray) -> Optional[np.ndarray]:
        """
        Extract face embedding from image
        
        Args:
            image: Input image as numpy array (BGR format)
            
        Returns:
            Face embedding vector or None if no face detected
        """
        if image is None:
            logger.warning("No image provided")
            return None
        
        try:
            # Get face analysis results
            faces = self.app.get(image)
            
            if len(faces) == 0:
                logger.warning("No face detected in image")
                return None
            
            if len(faces) > 1:
                logger.info(f"Multiple faces detected ({len(faces)}), using the largest face")
                # Use the largest face (by area)
                faces = sorted(faces, key=lambda x: (x.bbox[2] - x.bbox[0]) * (x.bbox[3] - x.bbox[1]), reverse=True)
            
            # Extract embedding
            embedding = faces[0].embedding
            return embedding
            
        except Exception as e:
            logger.error(f"Error extracting face embedding: {e}")
            return None
    
    def compare_faces(self, embedding1: np.ndarray, embedding2: np.ndarray) -> float:
        """
        Compare two face embeddings and return similarity score
        
        Args:
            embedding1: First face embedding
            embedding2: Second face embedding
            
        Returns:
            Similarity score between 0 and 1 (higher = more similar)
        """
        if embedding1 is None or embedding2 is None:
            return 0.0
        
        try:
            # Cosine similarity
            similarity = np.dot(embedding1, embedding2) / (np.linalg.norm(embedding1) * np.linalg.norm(embedding2))
            # Normalize from [-1, 1] to [0, 1]
            similarity = (similarity + 1) / 2
            return float(similarity)
        except Exception as e:
            logger.error(f"Error comparing faces: {e}")
            return 0.0
    
    def match_document_and_selfie(self, document_image: np.ndarray, 
                                  selfie_image: np.ndarray, 
                                  threshold: float = 0.65) -> Dict:
        """
        Match document photo against selfie
        
        Args:
            document_image: Document photo as numpy array
            selfie_image: Selfie as numpy array
            threshold: Similarity threshold for matching
            
        Returns:
            Dictionary with match results
        """
        # Extract embeddings
        doc_embedding = self.extract_face_embedding(document_image)
        selfie_embedding = self.extract_face_embedding(selfie_image)
        
        result = {
            'match': False,
            'similarity': 0.0,
            'document_face_detected': doc_embedding is not None,
            'selfie_face_detected': selfie_embedding is not None,
            'message': ''
        }
        
        # Check face detection
        if not result['document_face_detected']:
            result['message'] = "No face detected in document image"
            return result
        
        if not result['selfie_face_detected']:
            result['message'] = "No face detected in selfie"
            return result
        
        # Compare faces
        similarity = self.compare_faces(doc_embedding, selfie_embedding)
        result['similarity'] = similarity
        result['match'] = similarity >= threshold
        
        if result['match']:
            result['message'] = f"✅ Match successful! Similarity: {similarity:.2%}"
        else:
            result['message'] = f"❌ Match failed. Similarity: {similarity:.2%} (Threshold: {threshold:.0%})"
        
        return result
    
    def get_face_bbox(self, image: np.ndarray) -> Optional[List[int]]:
        """
        Get bounding box of detected face
        
        Args:
            image: Input image
            
        Returns:
            Bounding box [x1, y1, x2, y2] or None if no face
        """
        faces = self.app.get(image)
        if len(faces) == 0:
            return None
        
        # Return the largest face
        largest_face = max(faces, key=lambda x: (x.bbox[2] - x.bbox[0]) * (x.bbox[3] - x.bbox[1]))
        return largest_face.bbox.astype(int).tolist()
    
    def draw_face_boxes(self, image: np.ndarray, color: Tuple[int, int, int] = (0, 255, 0)) -> np.ndarray:
        """
        Draw bounding boxes around detected faces
        
        Args:
            image: Input image
            color: BGR color for boxes
            
        Returns:
            Image with bounding boxes drawn
        """
        result_image = image.copy()
        faces = self.app.get(image)
        
        for face in faces:
            bbox = face.bbox.astype(int)
            cv2.rectangle(result_image, (bbox[0], bbox[1]), (bbox[2], bbox[3]), color, 2)
            
            # Add confidence score
            confidence = face.det_score if hasattr(face, 'det_score') else 1.0
            cv2.putText(result_image, f"{confidence:.2f}", (bbox[0], bbox[1]-10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
        
        return result_image