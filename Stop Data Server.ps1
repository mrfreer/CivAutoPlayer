$ErrorActionPreference = 'Stop'
$processFile = Join-Path $PSScriptRoot 'telemetry/service-processes.json'
if (-not (Test-Path -LiteralPath $processFile)) { Write-Output 'No data service process record.'; return }
$serviceState = Get-Content -LiteralPath $processFile -Raw | ConvertFrom-Json
foreach ($servicePid in @($serviceState.uploader_pid,$serviceState.server_pid)) {
    $serviceProcess = Get-CimInstance Win32_Process -Filter "ProcessId=$servicePid"
    if ($serviceProcess.Name -eq 'python.exe' -and $serviceProcess.CommandLine -match 'telemetry_server.py|telemetry_uploader.py' -and
        $serviceProcess.ExecutablePath -eq 'C:\Users\David\AppData\Local\Programs\Python\Python313\python.exe') {
        Stop-Process -Id $servicePid
    }
}
Write-Output 'Collector and uploader stopped. Game workers and local recordings are unchanged.'
