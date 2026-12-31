$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
$stopScript = Join-Path $PSScriptRoot "stop_suite.ps1"
$startScript = Join-Path $PSScriptRoot "start_suite.ps1"

Write-Host "=== RESETTING HOPPER SECURE AI SUITE (ONE-CLICK REFRESH) ===" -ForegroundColor Cyan
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $stopScript

Get-ChildItem -Path $root -Recurse -Directory -Filter "__pycache__" -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
$auditFile = Join-Path $root "src\hopper_suite\audit.jsonl"
if (Test-Path $auditFile) {
    $stamp = (Get-Date).ToString("yyyyMMdd-HHmmss")
    Move-Item -Path $auditFile -Destination (Join-Path $root "src\hopper_suite\audit-$stamp.jsonl") -Force -ErrorAction SilentlyContinue
}
Write-Host "[OK] Cleared bytecode caches and rotated audit ledger to fresh SHA-256 genesis chain." -ForegroundColor Green

& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $startScript
Write-Host "=== ONE-CLICK REFRESH COMPLETE ===" -ForegroundColor Cyan
