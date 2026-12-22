# One-time setup: Python 3.12 venv + backend packages, frontend packages + build.
# Run from the repository root:  .\scripts\setup.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
if (-not (Test-Path .venv)) { py -3.12 -m venv .venv }
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install -r requirements.txt
npm ci --prefix app/frontend
npm run build --prefix app/frontend
Write-Host "Setup done. Start the demo with:  py run.py"
