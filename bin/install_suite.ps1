$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$verifyScript = Join-Path $PSScriptRoot "verify_suite.ps1"
$startScript = Join-Path $PSScriptRoot "start_suite.ps1"
$stopScript = Join-Path $PSScriptRoot "stop_suite.ps1"
$resetScript = Join-Path $PSScriptRoot "reset_suite.ps1"
$proxyScript = Join-Path $root "src\hopper_suite\proxy.py"

Write-Host "=== INSTALLING HOPPER SECURE AI SUITE ===" -ForegroundColor Cyan
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $verifyScript
if ($LASTEXITCODE -ne 0) { throw "INSTALL_ABORTED: Verification failed." }

$pyExe = (Get-Command python).Source
$action = New-ScheduledTaskAction -Execute $pyExe -Argument "`"$proxyScript`"" -WorkingDirectory (Split-Path $proxyScript -Parent)
$trigger = New-ScheduledTaskTrigger -AtLogOn
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 0)
Register-ScheduledTask -TaskName "HopperBandpassProxy" -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
Start-ScheduledTask -TaskName "HopperBandpassProxy"

$desktop = [Environment]::GetFolderPath("Desktop")
$wsh = New-Object -ComObject WScript.Shell
$shortcuts = @(
    @{ Name = "Start Secure AI.lnk"; Script = $startScript; Desc = "Start Secure Local AI (One-Click Go)" },
    @{ Name = "Reset Secure AI.lnk"; Script = $resetScript; Desc = "Reset & Refresh Secure Local AI (One-Click Refresh)" },
    @{ Name = "Stop Secure AI.lnk"; Script = $stopScript; Desc = "Stop Secure Local AI (One-Click Off)" }
)
foreach ($item in $shortcuts) {
    $lnkPath = Join-Path $desktop $item.Name
    $sc = $wsh.CreateShortcut($lnkPath)
    $sc.TargetPath = "powershell.exe"
    $sc.Arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$($item.Script)`""
    $sc.WorkingDirectory = $root
    $sc.Description = $item.Desc
    $sc.Save()
    Write-Host "[OK] Created Desktop shortcut: $lnkPath" -ForegroundColor Green
}
Write-Host "[OK] Registered HopperBandpassProxy background service (127.0.0.1:11435)." -ForegroundColor Green
Write-Host "=== INSTALLATION COMPLETE ===" -ForegroundColor Cyan
