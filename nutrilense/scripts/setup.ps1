# NutriLense setup for Windows 11 PowerShell. Run from the project root:  .\scripts\setup.ps1
# Optional flags:  -WithPaddle   (better OCR, large download)   -SkipFrontend
param([switch]$WithPaddle, [switch]$SkipFrontend)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location "$root\backend"

Write-Host "== Python virtual environment ==" -ForegroundColor Green
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { throw "Python 3.10-3.12 not found. Install from python.org and tick 'Add to PATH'." }
python -m venv .venv
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
if ($WithPaddle) { & .\.venv\Scripts\python.exe -m pip install -r requirements-ocr.txt }

Write-Host "== Tesseract check ==" -ForegroundColor Green
$tess = Get-Command tesseract -ErrorAction SilentlyContinue
if (-not $tess) {
  Write-Warning "Tesseract is not on PATH. Install it from https://github.com/UB-Mannheim/tesseract/wiki and add its folder (usually C:\Program Files\Tesseract-OCR) to PATH, or use -WithPaddle. Typed input works without OCR."
}

if (-not $SkipFrontend) {
  Write-Host "== Frontend ==" -ForegroundColor Green
  if (-not (Get-Command npm -ErrorAction SilentlyContinue)) { throw "Node.js 18+ not found. Install from nodejs.org." }
  Set-Location "$root\frontend"
  npm install
}
Write-Host "Done. Start with .\scripts\run_backend.ps1 and .\scripts\run_frontend.ps1" -ForegroundColor Green
