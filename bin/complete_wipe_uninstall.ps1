param([switch]$Force)
$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot

if (-not $Force) {
    $ans = Read-Host "WARNING: This will permanently delete Hopper Secure AI Suite, all audit logs, caches, scheduled tasks, and shortcuts in $root. Type WIPE to confirm"
    if ($ans -ne "WIPE") { Write-Host "Uninstall aborted." -ForegroundColor Yellow; exit 1 }
}

Write-Host "=== COMPLETE WIPE UNINSTALL: HOPPER SECURE AI SUITE ===" -ForegroundColor Yellow
Stop-ScheduledTask -TaskName "HopperBandpassProxy" -ErrorAction SilentlyContinue
Unregister-ScheduledTask -TaskName "HopperBandpassProxy" -Confirm:$false -ErrorAction SilentlyContinue
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match "hopper_suite[\\/]+proxy\.py|pipeline_proxy\.py" } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

$desktop = [Environment]::GetFolderPath("Desktop")
foreach ($lnkName in @("Start Secure AI.lnk", "Reset Secure AI.lnk", "Stop Secure AI.lnk")) { $lp = Join-Path $desktop $lnkName; if (Test-Path $lp) { Remove-Item $lp -Force -ErrorAction SilentlyContinue } }

Get-ChildItem -Path $root -Recurse -Force -Include "audit.jsonl","*.log","__pycache__","*.egg-info" -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
Write-Host "[OK] Stopped background service, removed Desktop shortcut, and purged all audit logs and caches." -ForegroundColor Green

$parentDir = Split-Path -Parent $root
$cmd = "timeout /t 2 /nobreak >nul & rmdir /s /q `"$root`""
Start-Process -FilePath "cmd.exe" -ArgumentList "/c", $cmd -WorkingDirectory $parentDir -WindowStyle Hidden
Write-Host "[OK] Scheduled complete removal of directory: $root" -ForegroundColor Green
