# Restores the demo state from demo_backup\ (made by backup_demo.ps1; made now if missing).
# Stop the app first. The current app\state is kept as app\state.before-restore-<time>, never deleted.
#   .\scripts\restore_demo.ps1 [-Port 8000]
param([int]$Port = 8000)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "Run .\scripts\setup.ps1 first." }
try {
    Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 "http://127.0.0.1:$Port/api/health" | Out-Null
    throw "The app is running on 127.0.0.1:$Port. Stop it (Ctrl+C in its window), then run this again."
} catch [System.Net.WebException] { }   # nothing listening: good
if (-not (Test-Path demo_backup\beta_demo.sqlite)) {
    Write-Host "No backup yet: building the canonical demo state."
    & $py -I tools\demo_state.py canonical demo_backup
    if ($LASTEXITCODE -ne 0) { throw "could not build the canonical state" }
}
& $py -I tools\demo_state.py restore demo_backup app\state
if ($LASTEXITCODE -ne 0) { throw "restore failed" }
& $py -I tools\demo_state.py check app\state
if ($LASTEXITCODE -ne 0) { Write-Host "Restored, but it is not the canonical demo state (the backup was taken with -FromCurrent)." }
Write-Host "Start the demo with:  py run.py"
