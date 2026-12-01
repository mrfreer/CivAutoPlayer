$ErrorActionPreference='Stop'
$queueStop=Join-Path $PSScriptRoot 'build/profile-tournament-30-queue.STOP'
New-Item -ItemType File -Path $queueStop -Force | Out-Null
$pendingReceipt=Join-Path $PSScriptRoot 'build/profile-continuation-pending.json'
if(Test-Path -LiteralPath $pendingReceipt){
    $pending=Get-Content -LiteralPath $pendingReceipt -Raw | ConvertFrom-Json
    $pendingFolder=[IO.Path]::GetFullPath([string]$pending.output)
    $pendingBase=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot 'comparisons'))+[IO.Path]::DirectorySeparatorChar
    if(-not $pendingFolder.StartsWith($pendingBase,[StringComparison]::OrdinalIgnoreCase)){throw 'Unexpected continuation directory'}
    New-Item -ItemType File -Path (Join-Path $pendingFolder 'STOP') -Force | Out-Null
}
$receipt=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'build/profile-tournament-latest.json') -Raw | ConvertFrom-Json
$folder=[IO.Path]::GetFullPath([string]$receipt.output)
$base=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot 'comparisons'))+[IO.Path]::DirectorySeparatorChar
if(-not $folder.StartsWith($base,[StringComparison]::OrdinalIgnoreCase)){throw 'Unexpected tournament directory'}
New-Item -ItemType File -Path (Join-Path $folder 'STOP') -Force | Out-Null
Write-Output 'Tournament stop requested. All results are retained.'
