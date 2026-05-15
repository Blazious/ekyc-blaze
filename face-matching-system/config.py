import os

class Config:
    # Model configuration
    INSIGHTFACE_MODEL = 'buffalo_l'  # Options: buffalo_l, antelopev2, buffalo_m
    DET_SIZE = (640, 640)
    
    # Face matching thresholds
    SIMILARITY_THRESHOLD = 0.65  # Adjust based on your needs (0.0 to 1.0)
    # Lower threshold = stricter matching, higher = more lenient
    
    # Image processing
    MAX_IMAGE_SIZE = 1024  # Max dimension for input images
    JPEG_QUALITY = 95  # Quality for saving JPEGs
    
    # Output
    OUTPUT_DIR = 'outputs'
    os.makedirs(OUTPUT_DIR, exist_ok=True)