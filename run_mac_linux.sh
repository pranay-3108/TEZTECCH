#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
if ! command -v ffmpeg >/dev/null 2>&1 || ! command -v ffprobe >/dev/null 2>&1; then
  echo "FFmpeg and FFprobe must be installed and available in PATH."
  exit 1
fi
if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
echo "Teztech Video Studio: http://127.0.0.1:8000"
python -m uvicorn app:app --host 127.0.0.1 --port 8000
