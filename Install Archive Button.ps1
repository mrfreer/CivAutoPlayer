$ErrorActionPreference = 'Stop'
$protocolName = 'civautoplayer-archive'
$protocolKey = 'HKCU:\Software\Classes\' + $protocolName
$pythonWindowless = 'C:\Users\David\AppData\Local\Programs\Python\Python313\pythonw.exe'
$scriptPath = Join-Path $PSScriptRoot 'archive_now.py'
if (-not (Test-Path -LiteralPath $pythonWindowless)) { throw 'Python runtime missing.' }
if (-not (Test-Path -LiteralPath $scriptPath)) { throw 'Local archive action missing.' }
# Deliberately omit %1: the website cannot supply command arguments or paths.
$handlerCommand = '"' + $pythonWindowless + '" "' + $scriptPath + '"'
$commandKey = $protocolKey + '\shell\open\command'
if (Test-Path -LiteralPath $commandKey) {
    $existingCommand = (Get-Item -LiteralPath $commandKey).GetValue('')
    if ($existingCommand -ne $handlerCommand) { throw 'This protocol already belongs to another application.' }
}
New-Item -Path $protocolKey -Force | Out-Null
Set-Item -LiteralPath $protocolKey -Value 'URL:Civ Auto Player Archive'
New-ItemProperty -LiteralPath $protocolKey -Name 'URL Protocol' -Value '' -PropertyType String -Force | Out-Null
New-ItemProperty -LiteralPath $protocolKey -Name 'FriendlyTypeName' -Value 'Civ Auto Player Archive' -PropertyType String -Force | Out-Null
New-Item -Path $commandKey -Force | Out-Null
Set-Item -LiteralPath $commandKey -Value $handlerCommand
Write-Output 'Website archive button connected to this computer. No URI arguments are executed.'
