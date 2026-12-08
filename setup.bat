@echo off
title Omid setup
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo Python 3.10+ is required: https://www.python.org/downloads/
    pause
    exit /b 1
)

if not exist venv\Scripts\python.exe python -m venv venv
call venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -r requirements-ocr.txt || echo [info] OCR support skipped - scanned PDFs will not be readable.
pip install -r requirements-voice.txt || echo [info] Voice input skipped.

where ollama >nul 2>nul
if errorlevel 1 (
    echo.
    echo Ollama is not installed. Download it from https://ollama.com/download and run setup.bat again.
    pause
    exit /b 1
)

echo.
echo Downloading the recommended models for this PC (this can take a while)...
python -m local_agent pull
ollama create omid -f models\Omid.Modelfile
ollama create omid-fast -f models\Omid-Fast.Modelfile
python -m local_agent doctor
echo.
echo Done! Start Omid with start.bat
pause
