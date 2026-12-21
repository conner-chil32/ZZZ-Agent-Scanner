@echo off
setlocal
cd /d "%~dp0"
if not defined TESSERACT_CMD if exist "%ProgramFiles%\Tesseract-OCR\tesseract.exe" set "TESSERACT_CMD=%ProgramFiles%\Tesseract-OCR\tesseract.exe"
if not defined TESSERACT_CMD if exist "C:\msys64\ucrt64\bin\tesseract.exe" set "TESSERACT_CMD=C:\msys64\ucrt64\bin\tesseract.exe"
if not exist .build-env\Scripts\python.exe py -3.12 -m venv .build-env
if errorlevel 1 goto fail
.build-env\Scripts\python.exe -m pip install -r requirements-build.txt || goto fail
.build-env\Scripts\python.exe build.py || goto fail
echo Share the ZIP in release.
pause
exit /b 0
:fail
echo Build failed. Check the error above and README.md.
pause
exit /b 1
