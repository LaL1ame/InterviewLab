@echo off
REM InterviewLab - One-click start for Windows
REM Double-click this file, or run: .\start.bat

setlocal
cd /d "%~dp0"

REM Check Python
where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH.
    echo Please install Python 3.11+ from https://python.org
    pause
    exit /b 1
)

REM Frontend is already built into frontend\dist - no Node.js required.

REM Setup Python venv if needed
if not exist ".venv\Scripts\python.exe" (
    echo [SETUP] Creating Python virtual environment...
    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -q -U pip
    .\.venv\Scripts\python.exe -m pip install -q -r backend\requirements.txt
)

REM Start backend (serves the built frontend on port 8000)
echo [INFO] Starting InterviewLab on http://127.0.0.1:8000
echo [INFO] Press Ctrl+C to stop.
.\.venv\Scripts\python.exe backend\run.py

pause
