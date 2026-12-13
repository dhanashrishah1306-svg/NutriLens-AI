#!/usr/bin/env bash
cd "$(dirname "$0")/../backend" && .venv/bin/python -m uvicorn nutrilense.api:app --reload --host 127.0.0.1 --port 8000
