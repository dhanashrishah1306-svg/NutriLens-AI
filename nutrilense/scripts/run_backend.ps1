# Starts the API on http://127.0.0.1:8000
$root = Split-Path -Parent $PSScriptRoot
Set-Location "$root\backend"
& .\.venv\Scripts\python.exe -m uvicorn nutrilense.api:app --reload --host 127.0.0.1 --port 8000
