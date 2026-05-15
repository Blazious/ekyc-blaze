"""
Main entry point for the KYC Document Extractor.
"""
from pathlib import Path
import sys


sys.path.insert(0, str(Path(__file__).parent))

from ui.gradio_app import main


if __name__ == "__main__":
    main()

