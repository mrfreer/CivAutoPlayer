$ErrorActionPreference = 'Stop'
$receipt = Join-Path $PSScriptRoot 'telemetry/server-archive/process.json'
if (Test-Path -LiteralPath $receipt) {
    $saved = Get-Content -LiteralPath $receipt -Raw | ConvertFrom-Json
    $existing = Get-CimInstance Win32_Process -Filter "ProcessId=$($saved.pid)"
    if ($existing.Name -eq 'python.exe' -and $existing.CommandLine -match 'server_archive.py') {
        Write-Output 'The server archive downloader is already running.'
        exit 0
    }
}
$folder = Join-Path $PSScriptRoot 'telemetry/server-archive'
New-Item -ItemType Directory -Path $folder -Force | Out-Null
$process = Start-Process 'C:\Users\David\AppData\Local\Programs\Python\Python313\python.exe' `
    -ArgumentList @('server_archive.py','--watch','--interval','300') -WorkingDirectory $PSScriptRoot `
    -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $folder 'download.log') `
    -RedirectStandardError (Join-Path $folder 'download-error.log')
@{pid=$process.Id;interval=300;root=$folder;direction='server-to-desktop'} | ConvertTo-Json |
    Set-Content -LiteralPath $receipt -Encoding utf8
Write-Output "Server recordings download every five minutes while this computer is awake. Archive: $folder"
