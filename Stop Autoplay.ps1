$ErrorActionPreference = 'Stop'
$sessionPath = Join-Path $PSScriptRoot 'build/baseline-session.json'
$outputRoot = 'comparisons'
if (-not (Test-Path -LiteralPath $sessionPath)) {
    $sessionPath = Join-Path $PSScriptRoot 'build/autoplay-session.json'
    $outputRoot = 'batches'
}
if (-not (Test-Path -LiteralPath $sessionPath)) { throw 'No recorded Autoplay session exists yet.' }
$session = Get-Content -LiteralPath $sessionPath -Raw | ConvertFrom-Json
$base = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot $outputRoot)) + [IO.Path]::DirectorySeparatorChar
$batchFolder = [IO.Path]::GetFullPath([string]$session.output)
if (-not $batchFolder.StartsWith($base,[StringComparison]::OrdinalIgnoreCase)) { throw 'Unexpected Autoplay output directory' }
New-Item -ItemType File -Path (Join-Path $batchFolder 'STOP') -Force | Out-Null
Write-Output 'Stop requested for the recorded Autoplay session. Results are retained.'
