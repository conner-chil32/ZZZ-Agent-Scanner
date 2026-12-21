"""Paths held in common by the source tree and the portable application."""
import os
import sys
from pathlib import Path

FROZEN = getattr(sys, 'frozen', False)
ROOT = Path(sys.executable if FROZEN else __file__).resolve().parent
OCR = ROOT / 'runtime' / 'ocr'
TESS = OCR / ('tesseract.exe' if os.name == 'nt' else 'tesseract')

def configure():
    if not FROZEN:
        return
    os.environ['PLAYWRIGHT_BROWSERS_PATH'] = str(ROOT / 'runtime' / 'browsers')
    os.environ['TESSDATA_PREFIX'] = str(OCR / 'tessdata')
    if os.name != 'nt':
        os.environ['PLAYWRIGHT_NODEJS_PATH'] = str(ROOT / 'runtime' / 'node-launcher')
    if os.name == 'nt':
        # Keep stderr available to the Playwright transport in a windowed bundle.
        if sys.stderr is None:
            sys.stderr = open(os.devnull, 'w')
        if sys.stdout is None:
            sys.stdout = open(os.devnull, 'w')

def catalog_command():
    if FROZEN:
        return [sys.executable, '--catalog']
    return [sys.executable, str(ROOT / 'app.py')]
