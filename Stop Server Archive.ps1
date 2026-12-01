$ErrorActionPreference = 'Stop'
$receipt = Join-Path $PSScriptRoot 'telemetry/server-archive/process.json'
if (Test-Path -LiteralPath $receipt) {
    $saved = Get-Content -LiteralPath $receipt -Raw | ConvertFrom-Json
    $existing = Get-CimInstance Win32_Process -Filter "ProcessId=$($saved.pid)"
    if ($existing.Name -eq 'python.exe' -and $existing.CommandLine -match 'server_archive.py') {
        Stop-Process -Id $existing.ProcessId
        Write-Output 'Archive downloads stopped. Server recordings remain queued.'
    }
}
