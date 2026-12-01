param(
    [ValidateSet('Greeks','Egyptians','Romans')][string]$Civilization = 'Greeks',
    [ValidateRange(1,150)][int]$Turns = 60,
    [switch]$HutScreenAudit
)
$ErrorActionPreference = 'Stop'
$pythonRuntime = 'C:\Users\David\AppData\Local\Programs\Python\Python313\python.exe'
$buildFolder = Join-Path $PSScriptRoot 'build'
New-Item -ItemType Directory -Path $buildFolder -Force | Out-Null
$logPrefix = Join-Path $buildFolder ('baseline-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
$launchArguments = @('tools/run_fresh_hut_games.py', '--civilization', $Civilization, '--turns', "$Turns")
if ($HutScreenAudit) { $launchArguments += '--hut-screen-audit' }
$process = Start-Process -FilePath $pythonRuntime -ArgumentList $launchArguments `
    -WorkingDirectory $PSScriptRoot -WindowStyle Hidden `
    -RedirectStandardOutput ($logPrefix + '.log') `
    -RedirectStandardError ($logPrefix + '-error.log') -PassThru
Write-Output "Baseline supervisor started (PID $($process.Id)); check logs for launch validation."
Write-Output "One $Civilization game, up to $Turns turns or 30 minutes."
Write-Output "Logs: $logPrefix.log and $logPrefix-error.log"
Write-Output 'Receipt: build/baseline-session.json. Stop: Stop Autoplay.ps1 or F12.'
