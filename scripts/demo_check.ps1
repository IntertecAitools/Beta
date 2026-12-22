# Pre-demo check (Part 1.2): setup, then tools\demo_check.py. Prints PASS or FAIL per item.
# Run from a fresh clone (or any checkout) in PowerShell:
#   .\scripts\demo_check.ps1               setup + every check (about 5 minutes)
#   .\scripts\demo_check.ps1 -SkipSetup    checks only
# Needs Python 3.12 (py -3.12), Node.js 20+ and Microsoft Edge (headless; your browser profile is not used).
param([switch]$SkipSetup, [int]$Port = 8799)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
if (-not $SkipSetup) {
    Write-Host "== setup =="
    & (Join-Path $PSScriptRoot "setup.ps1")
    if (-not $?) { Write-Host "FAIL  setup"; exit 1 }
    Write-Host "PASS  setup"
}
$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { Write-Host "FAIL  setup (no .venv; run without -SkipSetup)"; exit 1 }
Write-Host "== checks =="
& $py -I tools\demo_check.py --port $Port
exit $LASTEXITCODE
