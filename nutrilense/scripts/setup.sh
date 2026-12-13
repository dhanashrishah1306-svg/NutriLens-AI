#!/usr/bin/env bash
# NutriLense setup for macOS / Linux. Run from the project root:  bash scripts/setup.sh [--paddle] [--skip-frontend]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/backend"
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
[[ " $* " == *" --paddle "* ]] && .venv/bin/python -m pip install -r requirements-ocr.txt
command -v tesseract >/dev/null || echo "WARNING: Tesseract not found. Install: 'sudo apt install tesseract-ocr' or 'brew install tesseract'."
if [[ " $* " != *" --skip-frontend "* ]]; then
  command -v npm >/dev/null || { echo "Node.js 18+ is required for the frontend"; exit 1; }
  (cd "$ROOT/frontend" && npm install)
fi
echo "Done. Run: bash scripts/run_backend.sh   and   bash scripts/run_frontend.sh"
