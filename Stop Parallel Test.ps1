$ErrorActionPreference = 'Stop'
Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot 'batches') -Directory -Filter 'parallel-test-*' | ForEach-Object {
    Get-ChildItem -LiteralPath $_.FullName -Directory -Filter 'worker-*' | ForEach-Object {
        $trials = Join-Path $_.FullName 'trials'
        if (Test-Path -LiteralPath $trials) {
            New-Item -ItemType File -Path (Join-Path $trials 'STOP') -Force | Out-Null
        }
    }
}
Write-Output 'Stop requested for parallel test workers.'
