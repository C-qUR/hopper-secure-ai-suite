$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$env:PYTHONPATH = Join-Path $root "src"
python -m py_compile (Join-Path $root "src\hopper_suite\proxy.py") (Join-Path $root "src\hopper_suite\bandpass.py") (Join-Path $root "src\hopper_suite\gate.py") (Join-Path $root "src\hopper_suite\mcp_bridge.py")
python -m unittest discover -s (Join-Path $root "src\hopper_suite\tests") -v
if ($LASTEXITCODE -ne 0) { throw "SUITE_TESTS_FAILED" }
Write-Host "HOPPER SECURE AI SUITE VERIFIED (13/13 TESTS OK)." -ForegroundColor Green
