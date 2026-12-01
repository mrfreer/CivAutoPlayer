param(
    [ValidateRange(1024,65535)][int]$Port = 8765,
    [string]$UploadUrl = '',
    [string[]]$Roots = @('batches/parallel-test-20261018-184340','batches/parallel-test-20261018-184404','batches/parallel-test-20261018-184432')
)
$ErrorActionPreference = 'Stop'
$pythonRuntime = 'C:\Users\David\AppData\Local\Programs\Python\Python313\python.exe'
$dataRoot = Join-Path $PSScriptRoot 'telemetry'
New-Item -ItemType Directory -Path $dataRoot -Force | Out-Null
$processFile = Join-Path $dataRoot 'service-processes.json'
if (Test-Path $processFile) {
    $previousService = Get-Content $processFile -Raw | ConvertFrom-Json
    foreach ($servicePid in @($previousService.server_pid,$previousService.uploader_pid)) {
        $existingService = Get-CimInstance Win32_Process -Filter "ProcessId=$servicePid"
        if ($existingService.CommandLine -match 'telemetry_server.py|telemetry_uploader.py') {
            throw 'The data collector or uploader is already running.'
        }
    }
}
Push-Location $PSScriptRoot
try {
    foreach ($recordingRoot in $Roots) {
        if (-not (Test-Path -LiteralPath $recordingRoot -PathType Container)) { throw "Recording root missing: $recordingRoot" }
    }
    foreach ($credentialSpec in @(@('dashboard','dashboard-credential.json','--admin'),@('david-desktop','desktop-credential.json',''))) {
        $credentialPath = Join-Path $dataRoot $credentialSpec[1]
        if (-not (Test-Path $credentialPath)) {
            $credentialArgs = @('telemetry_server.py','add-worker',$credentialSpec[0],'--credential',$credentialPath)
            if ($credentialSpec[2]) { $credentialArgs += $credentialSpec[2] }
            & $pythonRuntime @credentialArgs
            if ($LASTEXITCODE -ne 0) { throw 'Credential provisioning failed.' }
        }
    }
    $serverProcess = Start-Process $pythonRuntime -ArgumentList @('telemetry_server.py','serve','--port',$Port) `
        -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $dataRoot 'server.log') -RedirectStandardError (Join-Path $dataRoot 'server-error.log')
    Start-Sleep -Seconds 2
    if ($serverProcess.HasExited) { throw 'Collector failed to start; inspect telemetry/server-error.log.' }
    $health = Invoke-RestMethod "http://127.0.0.1:$Port/health" -TimeoutSec 5
    if ($health.status -ne 'ok') { throw 'Collector health check failed.' }
    $uploadState = 'telemetry/upload-state.json'
    $remoteConfigPath = Join-Path $dataRoot 'remote-config.json'
    if (-not $UploadUrl -and (Test-Path $remoteConfigPath)) {
        $remoteConfig = Get-Content $remoteConfigPath -Raw | ConvertFrom-Json
        $UploadUrl = $remoteConfig.url
        $uploadState = $remoteConfig.state
    }
    if (-not $UploadUrl) { $UploadUrl = "http://127.0.0.1:$Port" }
    $uploadArgs = @('telemetry_uploader.py','--credential','telemetry/desktop-credential.json','--watch','--url',$UploadUrl,'--state',$uploadState)
    foreach ($recordingRoot in $Roots) {
        $uploadArgs += @('--root',('"'+$recordingRoot+'"'))
    }
    $uploadProcess = Start-Process $pythonRuntime -ArgumentList $uploadArgs -WorkingDirectory $PSScriptRoot `
        -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $dataRoot 'uploader.log') `
        -RedirectStandardError (Join-Path $dataRoot 'uploader-error.log')
    @{server_pid=$serverProcess.Id;uploader_pid=$uploadProcess.Id;port=$Port;roots=$Roots} |
        ConvertTo-Json | Set-Content -LiteralPath $processFile -Encoding utf8
    Write-Output "Dashboard: http://127.0.0.1:$Port"
    Write-Output "Dashboard credential: $(Join-Path $dataRoot 'dashboard-credential.json')"
} finally { Pop-Location }
