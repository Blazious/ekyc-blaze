# Face Matching System

A production-ready face matching system that compares document photos with live selfies using InsightFace and Gradio.

## 🚀 Features

- **Face Detection**: Uses RetinaFace to detect faces in images
- **Face Recognition**: Uses ArcFace to generate face embeddings
- **Similarity Scoring**: Cosine similarity with configurable thresholds
- **Web Interface**: Gradio-based UI with webcam support
- **Real-time Processing**: Fast inference with GPU acceleration
- **Visual Feedback**: Bounding boxes and similarity scores displayed
- **Configurable**: Adjustable similarity threshold for different security needs

## 📋 Prerequisites

- Python 3.8 or higher
- CUDA-capable GPU (optional, for faster inference)
- Webcam (for live selfie capture)

## 🛠️ Installation

### 1. Clone the repository

```bash
git clone https://github.com/yourusername/face-matching-system.git
cd face-matching-system