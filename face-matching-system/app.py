import gradio as gr
import cv2
import numpy as np
from PIL import Image
import os
from datetime import datetime
import logging

from config import Config
from utils.face_matcher import FaceMatcher
from utils.image_processor import ImageProcessor

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize face matcher with error handling
try:
    face_matcher = FaceMatcher(
        model_name=Config.INSIGHTFACE_MODEL,
        det_size=Config.DET_SIZE,
        device_id=-1  # Use CPU for now (change to 0 if you have GPU)
    )
    logger.info(f"Face matcher initialized successfully")
except Exception as e:
    logger.error(f"Failed to initialize face matcher: {e}")
    raise

# Initialize image processor
image_processor = ImageProcessor()

def process_document_image(document):
    """Process uploaded document image"""
    if document is None:
        return None, "No document image uploaded"
    
    try:
        # Convert to numpy array
        if isinstance(document, np.ndarray):
            doc_image = document
        else:
            doc_image = np.array(document)
            if len(doc_image.shape) == 3 and doc_image.shape[2] == 3:
                doc_image = cv2.cvtColor(doc_image, cv2.COLOR_RGB2BGR)
        
        # Preprocess
        doc_image = image_processor.preprocess_image(doc_image, Config.MAX_IMAGE_SIZE)
        
        # Draw face box
        doc_with_box = face_matcher.draw_face_boxes(doc_image, (0, 255, 0))
        
        # Convert back to RGB for display
        doc_display = cv2.cvtColor(doc_with_box, cv2.COLOR_BGR2RGB)
        
        # Check if face detected
        face_detected = face_matcher.extract_face_embedding(doc_image) is not None
        
        if not face_detected:
            return doc_display, "⚠️ No face detected in document image"
        
        return doc_display, "✅ Face detected in document"
        
    except Exception as e:
        logger.error(f"Error processing document: {e}")
        return None, f"Error: {str(e)}"

def process_selfie(selfie):
    """Process selfie image"""
    if selfie is None:
        return None, "No selfie uploaded"
    
    try:
        # Convert to numpy array
        if isinstance(selfie, np.ndarray):
            selfie_image = selfie
        else:
            selfie_image = np.array(selfie)
            if len(selfie_image.shape) == 3 and selfie_image.shape[2] == 3:
                selfie_image = cv2.cvtColor(selfie_image, cv2.COLOR_RGB2BGR)
        
        # Preprocess
        selfie_image = image_processor.preprocess_image(selfie_image, Config.MAX_IMAGE_SIZE)
        
        # Draw face box
        selfie_with_box = face_matcher.draw_face_boxes(selfie_image, (0, 255, 0))
        
        # Convert back to RGB for display
        selfie_display = cv2.cvtColor(selfie_with_box, cv2.COLOR_BGR2RGB)
        
        # Check if face detected
        face_detected = face_matcher.extract_face_embedding(selfie_image) is not None
        
        if not face_detected:
            return selfie_display, "⚠️ No face detected in selfie"
        
        return selfie_display, "✅ Face detected in selfie"
        
    except Exception as e:
        logger.error(f"Error processing selfie: {e}")
        return None, f"Error: {str(e)}"

def compare_faces(document, selfie, threshold):
    """Compare document and selfie faces"""
    if document is None or selfie is None:
        return None, "Please upload both document image and selfie"
    
    try:
        # Process images
        if isinstance(document, np.ndarray):
            doc_image = document
        else:
            doc_image = np.array(document)
            if len(doc_image.shape) == 3 and doc_image.shape[2] == 3:
                doc_image = cv2.cvtColor(doc_image, cv2.COLOR_RGB2BGR)
        
        if isinstance(selfie, np.ndarray):
            selfie_image = selfie
        else:
            selfie_image = np.array(selfie)
            if len(selfie_image.shape) == 3 and selfie_image.shape[2] == 3:
                selfie_image = cv2.cvtColor(selfie_image, cv2.COLOR_RGB2BGR)
        
        # Preprocess
        doc_image = image_processor.preprocess_image(doc_image, Config.MAX_IMAGE_SIZE)
        selfie_image = image_processor.preprocess_image(selfie_image, Config.MAX_IMAGE_SIZE)
        
        # Compare faces
        result = face_matcher.match_document_and_selfie(
            doc_image, 
            selfie_image, 
            threshold=threshold
        )
        
        # Create comparison visualization
        comparison = image_processor.draw_comparison(
            doc_image, 
            selfie_image, 
            result['similarity'], 
            result['match']
        )
        
        # Convert to RGB for display
        comparison_display = cv2.cvtColor(comparison, cv2.COLOR_BGR2RGB)
        
        # Build result message
        message = result['message']
        
        # Add confidence information
        if result['document_face_detected'] and result['selfie_face_detected']:
            if result['similarity'] > 0.8:
                confidence = "Very High"
            elif result['similarity'] > 0.65:
                confidence = "High"
            elif result['similarity'] > 0.5:
                confidence = "Medium"
            else:
                confidence = "Low"
            message += f"\n\nConfidence: {confidence} (Score: {result['similarity']:.2%})"
        
        # Save result for logging
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        result_path = os.path.join(Config.OUTPUT_DIR, f"comparison_{timestamp}.jpg")
        cv2.imwrite(result_path, comparison)
        logger.info(f"Comparison result saved to {result_path}")
        
        return comparison_display, message
        
    except Exception as e:
        logger.error(f"Error comparing faces: {e}")
        return None, f"Error: {str(e)}"

# Create Gradio interface
def create_interface():
    with gr.Blocks(title="Face Matching System", theme=gr.themes.Soft()) as demo:
        gr.Markdown("""
        # 🎯 Face Matching System
        ### Compare document photo with live selfie using AI-powered face recognition
        
        This system uses **InsightFace** to detect faces and compare their embeddings to verify identity.
        """)
        
        with gr.Row():
            with gr.Column(scale=1):
                gr.Markdown("## 📄 Document Photo")
                document_input = gr.Image(
                    label="Upload Document Photo",
                    type="pil",
                    sources=["upload"]
                )
                document_status = gr.Textbox(label="Document Status", interactive=False)
                
                gr.Markdown("## 🤳 Selfie")
                selfie_input = gr.Image(
                    label="Upload Selfie",
                    type="pil",
                    sources=["upload", "webcam"]
                )
                selfie_status = gr.Textbox(label="Selfie Status", interactive=False)
                
                gr.Markdown("## ⚙️ Settings")
                threshold_slider = gr.Slider(
                    minimum=0.5,
                    maximum=0.9,
                    value=Config.SIMILARITY_THRESHOLD,
                    step=0.01,
                    label="Similarity Threshold",
                    info="Higher = stricter matching (recommended: 0.65-0.75)"
                )
                
                compare_btn = gr.Button("🔍 Compare Faces", variant="primary")
                
            with gr.Column(scale=1):
                gr.Markdown("## 📊 Comparison Result")
                comparison_output = gr.Image(label="Face Comparison", type="numpy")
                result_message = gr.Textbox(label="Result", interactive=False, lines=5)
        
        # Process document on upload
        document_input.change(
            fn=process_document_image,
            inputs=document_input,
            outputs=[document_input, document_status]
        )
        
        # Process selfie on upload
        selfie_input.change(
            fn=process_selfie,
            inputs=selfie_input,
            outputs=[selfie_input, selfie_status]
        )
        
        # Compare faces on button click
        compare_btn.click(
            fn=compare_faces,
            inputs=[document_input, selfie_input, threshold_slider],
            outputs=[comparison_output, result_message]
        )
    
    return demo

if __name__ == "__main__":
    try:
        demo = create_interface()
        # Changed to use 127.0.0.1 instead of 0.0.0.0
        demo.launch(
            server_name="127.0.0.1",  # Use localhost only
            server_port=7860,
            share=False,
            debug=False,
            inbrowser=True  # Auto-open browser
        )
    except Exception as e:
        logger.error(f"Failed to launch app: {e}")
        print(f"\n❌ Error: {e}")
        print("\nTry running with a different port:")
        print("python app.py --port 7861")