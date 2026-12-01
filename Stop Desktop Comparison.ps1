$ErrorActionPreference = 'Stop'
$session = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'build/desktop-comparison-session.json') -Raw | ConvertFrom-Json
$comparisonRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot 'comparisons')) + [IO.Path]::DirectorySeparatorChar
$output = [IO.Path]::GetFullPath([string]$session.output)
if (-not $output.StartsWith($comparisonRoot, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'The recorded comparison directory is outside this workspace.'
}
New-Item -ItemType File -Path (Join-Path $output 'STOP') -Force | Out-Null
Write-Output 'Desktop comparison stop requested. Other games and the server are unaffected.'
