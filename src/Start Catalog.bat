@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe py -3 -m venv .venv
if not exist .venv\Scripts\python.exe goto error
.venv\Scripts\python.exe -c "import tkinter, PIL, playwright.sync_api" >nul 2>&1
if errorlevel 1 goto install
if exist .venv\catalog-ready goto launch
:install
.venv\Scripts\python.exe -m pip install Pillow playwright || goto error
.venv\Scripts\python.exe -m playwright install chromium || goto error
echo ready>.venv\catalog-ready
:launch
.venv\Scripts\python.exe launch.py --catalog || goto error
exit /b
:error
echo Check Python, Tesseract, and the messages above.
pause
