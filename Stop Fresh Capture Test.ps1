$ErrorActionPreference='Stop'
$session=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'build/fresh-two-city-session.json') -Raw|ConvertFrom-Json
$base=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot 'batches'))+[IO.Path]::DirectorySeparatorChar
$target=[IO.Path]::GetFullPath([string]$session.output)
if(-not $target.StartsWith($base,[StringComparison]::OrdinalIgnoreCase)){throw 'Unexpected test directory'}
New-Item -ItemType File -Path (Join-Path $target 'STOP') -Force|Out-Null
Write-Output 'Stop requested for the fresh-game conquest test. All records will be retained.'
