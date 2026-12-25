@echo off
setlocal
cd /d "%~dp0"
set PY=src\.venv\Scripts\python.exe
if not exist %PY% py -3 -m venv src\.venv
if not exist %PY% goto error
%PY% -c "import tkinter, PIL" >nul 2>&1
if errorlevel 1 %PY% -m pip install Pillow || goto error
set PYTHONPATH=tools
%PY% -m game_data
if not errorlevel 1 exit /b 0
:error
echo Check the messages above. Install Python 3.12 or 3.13 with Tk and the py launcher.
pause
