# Starts the web app on http://localhost:5173 (backend must be running)
$root = Split-Path -Parent $PSScriptRoot
Set-Location "$root\frontend"
npm run dev
