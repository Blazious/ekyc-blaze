import cv2
import numpy as np
from PIL import Image
import io
from typing import Union, Optional
import logging

logger = logging.getLogger(__name__)

class ImageProcessor:
    @staticmethod
    def preprocess_image(image: Union[np.ndarray, Image.Image, str], 
                        max_size: int = 1024) -> np.ndarray:
        """
        Preprocess image for face detection
        
        Args:
            image: Input image (numpy array, PIL Image, or file path)
            max_size: Maximum dimension size
            
        Returns:
            Preprocessed image as numpy array (BGR format)
        """
        # Load image if path provided
        if isinstance(image, str):
            image = cv2.imread(image)
            if image is None:
                raise ValueError(f"Could not load image from path: {image}")
        
        # Convert PIL to numpy
        elif isinstance(image, Image.Image):
            image = np.array(image)
            # Convert RGB to BGR if needed
            if len(image.shape) == 3 and image.shape[2] == 3:
                image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
        
        # Ensure image is numpy array
        if not isinstance(image, np.ndarray):
            raise TypeError(f"Unsupported image type: {type(image)}")
        
        # Resize if too large
        height, width = image.shape[:2]
        if max(height, width) > max_size:
            scale = max_size / max(height, width)
            new_width = int(width * scale)
            new_height = int(height * scale)
            image = cv2.resize(image, (new_width, new_height))
        
        return image
    
    @staticmethod
    def image_to_numpy(image, is_bgr: bool = True) -> np.ndarray:
        """
        Convert various image formats to numpy array
        
        Args:
            image: Input image (numpy, PIL, or file path)
            is_bgr: Whether output should be in BGR format
            
        Returns:
            Image as numpy array
        """
        if image is None:
            return None
        
        # Handle file path
        if isinstance(image, str):
            image = cv2.imread(image)
            return image
        
        # Handle PIL Image
        if isinstance(image, Image.Image):
            if is_bgr:
                return cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
            return np.array(image)
        
        # Handle numpy array
        if isinstance(image, np.ndarray):
            if len(image.shape) == 2:  # Grayscale
                return cv2.cvtColor(image, cv2.COLOR_GRAY2BGR) if is_bgr else image
            return image
        
        raise TypeError(f"Cannot convert type {type(image)} to numpy array")
    
    @staticmethod
    def numpy_to_pil(image: np.ndarray) -> Image.Image:
        """
        Convert numpy array to PIL Image
        """
        if len(image.shape) == 3 and image.shape[2] == 3:
            # Convert BGR to RGB
            image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            return Image.fromarray(image_rgb)
        return Image.fromarray(image)
    
    @staticmethod
    def draw_comparison(document_img: np.ndarray, 
                        selfie_img: np.ndarray,
                        similarity: float,
                        match: bool) -> np.ndarray:
        """
        Create comparison visualization
        
        Args:
            document_img: Document image
            selfie_img: Selfie image
            similarity: Similarity score
            match: Whether faces match
            
        Returns:
            Combined comparison image
        """
        # Resize images to same height
        height = 400
        doc_resized = ImageProcessor.resize_to_height(document_img, height)
        selfie_resized = ImageProcessor.resize_to_height(selfie_img, height)
        
        # Add text overlay
        doc_with_text = doc_resized.copy()
        selfie_with_text = selfie_resized.copy()
        
        # Add similarity text
        color = (0, 255, 0) if match else (0, 0, 255)
        text = f"Similarity: {similarity:.1%}"
        
        cv2.putText(doc_with_text, "Document", (10, 30), 
                   cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
        cv2.putText(selfie_with_text, "Selfie", (10, 30), 
                   cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
        cv2.putText(selfie_with_text, text, (10, height - 20), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
        
        # Combine horizontally
        combined = np.hstack([doc_with_text, selfie_with_text])
        
        return combined
    
    @staticmethod
    def resize_to_height(image: np.ndarray, target_height: int) -> np.ndarray:
        """Resize image to target height while maintaining aspect ratio"""
        height, width = image.shape[:2]
        ratio = target_height / height
        target_width = int(width * ratio)
        return cv2.resize(image, (target_width, target_height))