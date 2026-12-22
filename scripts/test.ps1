# Full test suite: backend (pytest, includes the original counter tests) + frontend type-check.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
.\.venv\Scripts\python -m pytest -v
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
npm run typecheck --prefix app/frontend
