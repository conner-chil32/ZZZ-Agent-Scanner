"""Paths held in common by the source tree and the portable application."""
import os
import sys
from pathlib import Path

FROZEN = getattr(sys, 'frozen', False)
# Folder the user sees: beside the executable, or src/ in a checkout.
# Holds the editable W-Engine catalog, exports and the bundled runtime.
ROOT = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parents[1]
# Each new scan gets its own folder in here.
SCANS = ROOT / 'scans'
# Read-only artwork, fonts and templates. PyInstaller keeps these in _internal.
ASSETS = Path(sys._MEIPASS).resolve() if FROZEN else ROOT
# Private per-user state. Never placed beside the exports.
USER_DATA = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'AgentScanner'
BROWSER_PROFILE = USER_DATA / 'BrowserProfile'
# Written by launch.py when a packaged build cannot start.
STARTUP_LOG = Path.home() / 'AgentScanner-startup.log'

OCR = ROOT / 'runtime' / 'ocr'
TESS = OCR / ('tesseract.exe' if os.name == 'nt' else 'tesseract')

def latest_scan(folder=SCANS):
    """Most recently saved export, or None. Also looks in the default places, past and present."""
    found = []
    for path in (*Path(folder).glob('*/characters.json'), *SCANS.glob('*/characters.json'), *ROOT.glob('scan-*/characters.json')):
        try:
            info = path.stat()
        except OSError:
            continue
        # A scan stopped before its first agent leaves an empty export.
        if info.st_size > 100:
            found.append((info.st_mtime, path))
    return max(found)[1] if found else None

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
    return [sys.executable, str(ROOT / 'launch.py'), '--catalog']
