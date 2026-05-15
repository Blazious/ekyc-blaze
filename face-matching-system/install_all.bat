@echo off
echo ========================================
echo Installing Face Matching System
echo ========================================
echo.

:: Activate virtual environment
call venv310\Scripts\activate.bat

:: Upgrade pip
echo Upgrading pip...
python -m pip install --upgrade pip

:: Install numpy first (required for insightface)
echo Installing numpy...
pip install numpy==1.23.5

:: Install onnxruntime
echo Installing onnxruntime...
pip install onnxruntime==1.15.1

:: Install opencv
echo Installing opencv-python...
pip install opencv-python==4.8.1.78

:: Install insightface
echo Installing insightface...
pip install insightface==0.7.3

:: Install other dependencies
echo Installing gradio, Pillow, and scipy...
pip install gradio==4.8.0
pip install Pillow==10.1.0
pip install scipy==1.11.4

echo.
echo ========================================
echo Testing installation...
echo ========================================

python -c "import numpy; print('✓ NumPy:', numpy.__version__)"
python -c "import cv2; print('✓ OpenCV:', cv2.__version__)"
python -c "import onnxruntime; print('✓ ONNX Runtime:', onnxruntime.__version__)"
python -c "import insightface; print('✓ InsightFace:', insightface.__version__)"
python -c "import gradio; print('✓ Gradio:', gradio.__version__)"
python -c "import PIL; print('✓ Pillow:', PIL.__version__)"

echo.
echo ========================================
echo Installation complete!
echo ========================================
echo.
echo To run the application:
echo python app.py
echo.
pause