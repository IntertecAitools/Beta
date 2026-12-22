# Headless screenshots of app pages (never the user's browser or profile).
# Starts its own server on 127.0.0.1 with a throwaway state folder, shoots each route with headless Edge
# (throwaway profile), then stops the server and deletes the state and the profile.
# Usage (repository root):  powershell -ExecutionPolicy Bypass -File tools\screenshots.ps1 -Out docs\screenshots\after
param(
  [string]$Out = "docs\screenshots\after",
  [int]$Port = 8793,
  [string[]]$Routes = @("overview", "uc1a", "uc1b-single", "uc1b-schedule", "uc2", "uc3-costing", "uc3-approval", "data", "audit"),
  [string]$User = "",            # demo user id to preselect (localStorage), e.g. demo-gm-sales
  [int]$Height = 1400
)
$ErrorActionPreference = "Stop"
$Routes = @($Routes | ForEach-Object { $_ -split "," } | Where-Object { $_ })
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$edge = @("C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", "C:\Program Files\Microsoft\Edge\Application\msedge.exe") |
  Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $edge) { throw "Microsoft Edge not found" }
New-Item -ItemType Directory -Force $Out | Out-Null
$state = Join-Path $env:TEMP ("beta_shots_" + [guid]::NewGuid().ToString("N"))
$env:BETA_STATE_DIR = $state
$srv = Start-Process -FilePath ".venv\Scripts\python.exe" -ArgumentList "run.py", "--no-browser", "--port", "$Port" -PassThru -WindowStyle Hidden
try {
  for ($i = 0; $i -lt 80; $i++) { try { Invoke-RestMethod "http://127.0.0.1:$Port/api/health" | Out-Null; break } catch { Start-Sleep -Milliseconds 500 } }
  $ErrorActionPreference = "Continue"     # Edge writes harmless lines to stderr
  foreach ($r in $Routes) {
    $prof = Join-Path $env:TEMP ("edge-headless-" + [guid]::NewGuid().ToString("N"))
    $url = "http://127.0.0.1:$Port/?shot=1" + $(if ($User) { "&user=$User" } else { "" }) + "#$r"
    $file = Join-Path (Resolve-Path $Out) ("$r.png" -replace "[^A-Za-z0-9.\-]", "_")
    $eargs = @("--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars", "--user-data-dir=$prof",
      "--window-size=1440,$Height", "--virtual-time-budget=9000", "--screenshot=$file", $url)
    $job = Start-Job -ScriptBlock { param($e, $a) & $e @a 2>&1 | Out-Null } -ArgumentList $edge, $eargs
    if (-not (Wait-Job $job -Timeout 60)) {
      # Stop only this headless Edge (its own throwaway profile), then note the miss.
      Get-CimInstance Win32_Process -Filter "Name='msedge.exe'" | Where-Object { $_.CommandLine -like "*$prof*" } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
      Write-Host "$r timed out after 60 s; no screenshot"
    }
    Remove-Job $job -Force
    Start-Sleep -Milliseconds 1500
    Remove-Item -Recurse -Force $prof -ErrorAction SilentlyContinue
    Write-Host ("{0,-22} -> {1}" -f $r, $file)
  }
} finally {
  Stop-Process -Id $srv.Id -ErrorAction SilentlyContinue
  Start-Sleep -Milliseconds 800
  Remove-Item -Recurse -Force $state -ErrorAction SilentlyContinue
}
