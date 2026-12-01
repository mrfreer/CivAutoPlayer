$ErrorActionPreference = 'Stop'
$session = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'build/desktop-12hour-session.json') -Raw | ConvertFrom-Json
$base = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot 'batches')) + [IO.Path]::DirectorySeparatorChar
if ($session.local_only -and $session.worker_directories) {
    $outputRoot = [IO.Path]::GetFullPath([string]$session.output)
    if (-not $outputRoot.StartsWith($base,[StringComparison]::OrdinalIgnoreCase)) {throw 'Unexpected session directory'}
    New-Item -ItemType File -Path (Join-Path $outputRoot 'STOP') -Force | Out-Null
    Write-Output 'Stop requested for the local attacking test. Results are retained.'
    exit
}
$root = [IO.Path]::GetFullPath([string]$session.package)
if (-not $root.StartsWith($base,[StringComparison]::OrdinalIgnoreCase)) {throw 'Unexpected session directory'}
Get-ChildItem -LiteralPath (Join-Path $root 'data/batches') -Directory | ForEach-Object {
    Get-ChildItem -LiteralPath $_.FullName -Directory -Filter 'worker-*' | ForEach-Object {
        $trials = Join-Path $_.FullName 'trials'
        if (Test-Path -LiteralPath $trials) {
            New-Item -ItemType File -Path (Join-Path $trials 'STOP') -Force | Out-Null
        }
    }
}
Write-Output 'Stop requested for this desktop 12-hour session. Local results are retained.'
