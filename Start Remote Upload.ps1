param([string]$Url = 'https://167.99.233.125')
$ErrorActionPreference = 'Stop'
if (-not $Url.StartsWith('https://')) { throw 'Remote uploads require HTTPS.' }
$pythonRuntime = 'C:\Users\David\AppData\Local\Programs\Python\Python313\python.exe'
$dataRoot = Join-Path $PSScriptRoot 'telemetry'
$processFile = Join-Path $dataRoot 'service-processes.json'
$serviceState = Get-Content -LiteralPath $processFile -Raw | ConvertFrom-Json
$health = Invoke-RestMethod ($Url.TrimEnd('/')+'/health') -TimeoutSec 15
if ($health.status -ne 'ok') { throw 'Remote health check failed.' }
$oldUploader = Get-CimInstance Win32_Process -Filter "ProcessId=$($serviceState.uploader_pid)"
if ($oldUploader.Name -eq 'python.exe' -and $oldUploader.CommandLine -match 'telemetry_uploader.py') {
    Stop-Process -Id $oldUploader.ProcessId
    Wait-Process -Id $oldUploader.ProcessId -Timeout 10 -ErrorAction SilentlyContinue
}
$remoteState = 'telemetry/upload-remote-state.json'
$uploadArgs = @('telemetry_uploader.py','--credential','telemetry/desktop-credential.json','--watch',
    '--url',$Url,'--state',$remoteState,'--mode','summaries')
foreach ($recordingRoot in $serviceState.roots) { $uploadArgs += @('--root',('"'+$recordingRoot+'"')) }
$uploadProcess = Start-Process $pythonRuntime -ArgumentList $uploadArgs -WorkingDirectory $PSScriptRoot `
    -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $dataRoot 'remote-uploader.log') `
    -RedirectStandardError (Join-Path $dataRoot 'remote-uploader-error.log')
$serviceState.uploader_pid = $uploadProcess.Id
$serviceState | ConvertTo-Json | Set-Content -LiteralPath $processFile -Encoding utf8
@{url=$Url;state=$remoteState} | ConvertTo-Json | Set-Content (Join-Path $dataRoot 'remote-config.json') -Encoding utf8
Write-Output "Uploads now target $Url. Local episode files and the local collector remain available."
