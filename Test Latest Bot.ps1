$ErrorActionPreference = 'Stop'
$mutex = New-Object System.Threading.Mutex($false, 'Local\CivAutoPlayerDesktopTest')
$owned = $false
try {
    try { $owned = $mutex.WaitOne(0) } catch [System.Threading.AbandonedMutexException] { $owned = $true }
    if (-not $owned) { throw 'A desktop test is already running. Use Stop Civ Test to stop it.' }
    Set-Location -LiteralPath $PSScriptRoot
    & 'C:\Users\David\AppData\Local\Programs\Python\Python313\python.exe' 'tools/desktop_test.py'
    if ($LASTEXITCODE -ne 0) { throw "Test reporter exited $LASTEXITCODE" }
} catch {
    Write-Host $_ -ForegroundColor Red
} finally {
    if ($owned) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
    Read-Host 'Press Enter to close'
}
