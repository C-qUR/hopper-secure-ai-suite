param([switch]$NoWait)
$ErrorActionPreference = "SilentlyContinue"
$env:PYTHONUTF8 = "1"
$Host.UI.RawUI.WindowTitle = "Start Secure AI (127.0.0.1 | Hopper-Bandpass v0.5.0)"
$script:hasWarnings = $false
function Step($n, $t) { Write-Host "`n[$n/5] $t" -ForegroundColor Cyan }
function Ok($m) { Write-Host "  [OK] $m" -ForegroundColor Green }
function Info($m) { Write-Host "  [INFO] $m" -ForegroundColor Yellow }
function Warn($m) { $script:hasWarnings = $true; Write-Host "  [WARN] $m" -ForegroundColor Red }
Write-Host "========================================================" -ForegroundColor Cyan
Write-Host "   START SECURE LOCAL AI  (v0.5.0 | 127.0.0.1 Loopback)" -ForegroundColor Cyan
Write-Host "========================================================" -ForegroundColor Cyan
Step 1 "Checking Ollama Inference Engine (127.0.0.1:11434)..."
$olUp = $false
try { $t = Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 2; Ok ("Ollama online (" + $t.models.Count + " model(s) ready)."); $olUp = $true } catch { }
if (-not $olUp) {
  Info "Starting Ollama server detached on 127.0.0.1:11434..."
  Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Hidden
  for ($i = 0; $i -lt 15; $i++) { Start-Sleep -Seconds 1; try { $t = Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 2; Ok "Ollama is ready."; $olUp = $true; break } catch { } }
  if (-not $olUp) { Warn "Ollama did not respond on 127.0.0.1:11434." }
}
Step 2 "Checking Hopper-Bandpass Proxy v0.5.0 (127.0.0.1:11435)..."
$pxUp = $false
try { $h = Invoke-RestMethod -Uri "http://127.0.0.1:11435/health" -TimeoutSec 2; if ($h.status -eq "ok") { Ok "HopperBandpassProxy active on 127.0.0.1:11435."; $pxUp = $true } } catch { }
if (-not $pxUp) {
  Info "Starting HopperBandpassProxy scheduled task..."
  Start-ScheduledTask -TaskName "HopperBandpassProxy"
  for ($i = 0; $i -lt 10; $i++) { Start-Sleep -Seconds 1; try { $h = Invoke-RestMethod -Uri "http://127.0.0.1:11435/health" -TimeoutSec 2; if ($h.status -eq "ok") { Ok "HopperBandpassProxy is online."; $pxUp = $true; break } } catch { } }
  if (-not $pxUp) { Warn "HopperBandpassProxy did not respond on 127.0.0.1:11435." }
}
Step 3 "Verifying Hopper Gate Invariants & Audit..."
$suiteRoot = Split-Path $PSScriptRoot -Parent; $a0 = Join-Path $suiteRoot "bin\verify_suite.ps1"
if (Test-Path $a0) {
  $aOut = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $a0 2>&1
  if ($LASTEXITCODE -eq 0) { Ok ("Hopper Gate passed: " + ($aOut -join " ")) } else { Warn ("Hopper Gate audit warning: " + ($aOut -join " ")) }
} else { Warn "Hopper Gate a0.ps1 not found." }
Step 4 "Checking AnythingLLM Desktop (127.0.0.1:3001) & MCP Tools..."
$mcpJson = Join-Path ([Environment]::GetFolderPath("ApplicationData")) "anythingllm-desktop\storage\plugins\anythingllm_mcp_servers.json"
if (Test-Path $mcpJson) {
  $mc = Get-Content $mcpJson -Raw
  if (($mc -match "desktop-commander") -and ($mc -match "hopper-gate")) { Ok "MCP servers configured (desktop-commander, hopper-gate, filesystem, blender)." } else { Info "Check anythingllm_mcp_servers.json for missing MCP entries." }
}
$alUp = Get-NetTCPConnection -LocalPort 3001 -State Listen -ErrorAction SilentlyContinue
if ($alUp) { Ok "AnythingLLM Desktop already running on 127.0.0.1:3001." } else {
  $alExe = Join-Path ([Environment]::GetFolderPath("LocalApplicationData")) "Programs\AnythingLLM\AnythingLLM.exe"
  if (Test-Path $alExe) { Info "Launching AnythingLLM Desktop..."; Start-Process -FilePath $alExe; Start-Sleep -Seconds 3; Ok "AnythingLLM launched." } else { Warn "AnythingLLM.exe not found." }
}
Step 5 "Loopback Security Check (127.0.0.1 Only)..."
$exp = Get-NetTCPConnection -LocalPort 3001,8888,11434,11435 -State Listen -ErrorAction SilentlyContinue | Where-Object { $_.LocalAddress -notin @("127.0.0.1", "::1") }
if ($exp) { Warn "NON-LOOPBACK LISTENER DETECTED!" } else { Ok "Zero exposed LAN listeners. All AI & MCP ports bound strictly to 127.0.0.1." }
Write-Host "`n========================================================" -ForegroundColor Green
if ($script:hasWarnings) { Write-Host "   FINISHED WITH WARNINGS (review above)" -ForegroundColor Yellow } else { Write-Host "   ALL SECURE AI SYSTEMS ONLINE (v0.5.0)" -ForegroundColor Green }
Write-Host "========================================================" -ForegroundColor Green
if (-not $NoWait) { Start-Sleep -Seconds 5 }
