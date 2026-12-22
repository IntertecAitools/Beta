# Makes the demo backup in demo_backup\ (not in git).
#   .\scripts\backup_demo.ps1               build the canonical demo state: Q-DEMO-0001 pending GM Sales, nothing else
#   .\scripts\backup_demo.ps1 -FromCurrent  copy the current app\state instead (safe while the app runs)
param([switch]$FromCurrent)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "Run .\scripts\setup.ps1 first." }
if ($FromCurrent) { & $py -I tools\demo_state.py backup app\state demo_backup }
else { & $py -I tools\demo_state.py canonical demo_backup }
if ($LASTEXITCODE -ne 0) { throw "backup failed" }
& $py -I tools\demo_state.py check demo_backup
exit $LASTEXITCODE
