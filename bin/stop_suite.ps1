$ErrorActionPreference = "Continue"
Write-Host "=== STOPPING HOPPER SECURE AI SUITE (ONE-CLICK OFF) ===" -ForegroundColor Yellow
Stop-ScheduledTask -TaskName "HopperBandpassProxy" -ErrorAction SilentlyContinue
Get-Process -Name "AnythingLLM*", "ollama*" -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match "hopper_suite[\\/]+proxy\.py|pipeline_proxy\.py" } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Sleep -Seconds 1
$open = Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Where-Object LocalPort -In @(3001,8888,11434,11435)
if ($open) { Write-Host "[WARN] Some ports still closing: $($open.LocalPort -join ',')" -ForegroundColor Yellow } else { Write-Host "[OK] All local AI services stopped (ports 3001, 8888, 11434, 11435 closed)." -ForegroundColor Green }
