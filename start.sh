#!/usr/bin/env bash
# InterviewLab - One-click start for Linux/macOS

set -e
cd "$(dirname "$0")"

if ! command -v python3 &> /dev/null; then
    echo "[ERROR] python3 is not installed. Please install Python 3.11+."
    exit 1
fi

if [ ! -x ".venv/bin/python" ]; then
    echo "[SETUP] Creating Python virtual environment..."
    python3 -m venv .venv
    ./.venv/bin/python -m pip install -q -U pip
    ./.venv/bin/python -m pip install -q -r backend/requirements.txt
fi

echo "[INFO] Starting InterviewLab on http://127.0.0.1:8000"
echo "[INFO] Press Ctrl+C to stop."
./.venv/bin/python backend/run.py
