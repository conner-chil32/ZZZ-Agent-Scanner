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
# The export in each scan folder, and its name in scans from before 0.10.2.
EXPORT = 'data.json'
OLD_EXPORT = 'characters.json'
# Read-only artwork, fonts and templates. PyInstaller keeps these in _internal.
ASSETS = Path(sys._MEIPASS).resolve() if FROZEN else ROOT
# Private per-user state. Never placed beside the exports.
USER_DATA = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'AgentScanner'
BROWSER_PROFILE = USER_DATA / 'BrowserProfile'
# A downloaded installer waits here until it is run.
UPDATES = USER_DATA / 'Updates'
# Written by launch.py when a packaged build cannot start.
STARTUP_LOG = Path.home() / 'AgentScanner-startup.log'

OCR = ROOT / 'runtime' / 'ocr'
TESS = OCR / ('tesseract.exe' if os.name == 'nt' else 'tesseract')

def saved_scans(folder=SCANS):
    """Every saved export as (time, path), newest first. Also looks in the default places, past and present."""
    found = {}
    places = [(Path(folder), '*/'), (SCANS, '*/'), (ROOT, 'scan-*/')]
    for path in (p for place, inside in places for name in (EXPORT, OLD_EXPORT) for p in place.glob(inside + name)):
        try:
            info = path.stat()
        except OSError:
            continue
        # A scan stopped before its first agent leaves an empty export.
        if info.st_size > 100:
            # One for each folder, even if it holds both names or was found twice.
            home = path.parent.resolve()
            found[home] = max(found.get(home, (0, path)), (info.st_mtime, path))
    return sorted(found.values(), reverse=True)

def latest_scan(folder=SCANS):
    """Most recently saved export, or None."""
    return next((path for _, path in saved_scans(folder)), None)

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
