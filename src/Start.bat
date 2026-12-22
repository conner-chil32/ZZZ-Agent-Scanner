@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe py -3 -m venv .venv
if not exist .venv\Scripts\python.exe goto error
if exist .venv\ready-v3 goto launch
echo Preparing Agent Scanner for first use...
.venv\Scripts\python.exe -m pip install Pillow playwright numpy scipy || goto error
.venv\Scripts\python.exe -m playwright install chromium || goto error
.venv\Scripts\python.exe -c "import tkinter, agent_scanner.ui.desktop" || goto error
echo ready>.venv\ready-v3
:launch
.venv\Scripts\python.exe launch.py
if not errorlevel 1 exit /b 0
:error
echo Check the messages above. Install Python 3.12 or 3.13 with Tk and the py launcher.
pause
