"""Exercise Start Autoplay.ps1 with process creation intercepted (no game starts)."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class AutoplayEnvironmentTests(unittest.TestCase):
    def test_launcher_arguments_and_failure_propagation(self):
        root = Path(__file__).parent
        for fail in (False, True):
            with self.subTest(launch_fails=fail), tempfile.TemporaryDirectory(dir=root / 'build') as tmp:
                folder = Path(tmp)
                shutil.copyfile(root / 'Start Autoplay.ps1', folder / 'Start Autoplay.ps1')
                harness = folder / 'check.ps1'
                harness.write_text(r'''
param([string]$Root, [int]$FailLaunch)
$ErrorActionPreference = 'Stop'
$global:capturedArgs = $null
function Start-Process {
    param(
        [string]$FilePath,
        [string[]]$ArgumentList,
        [string]$WorkingDirectory,
        [string]$WindowStyle,
        [string]$RedirectStandardOutput,
        [string]$RedirectStandardError,
        [switch]$PassThru
    )
    $global:capturedArgs = $ArgumentList
    if ($FailLaunch) { throw 'simulated launch failure' }
    return [pscustomobject]@{ Id = 123 }
}
try {
    & (Join-Path $Root 'Start Autoplay.ps1') -Civilization Egyptians -Turns 80 -HutScreenAudit | Out-Null
    if ($FailLaunch) { throw 'Expected launch failure' }
} catch {
    if (-not $FailLaunch -or $_.Exception.Message -ne 'simulated launch failure') { throw }
}
if ($null -eq $global:capturedArgs) { throw 'Process launch not reached' }
$expected = @('tools/run_fresh_hut_games.py', '--civilization', 'Egyptians', '--turns', '80', '--hut-screen-audit')
if (($global:capturedArgs -join ' ') -ne ($expected -join ' ')) {
    throw "Unexpected arguments: $($global:capturedArgs -join ' ')"
}
if (-not (Test-Path (Join-Path $Root 'build'))) { throw 'build directory not created' }
''', encoding='utf-8')
                result = subprocess.run(
                    ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(harness),
                     '-Root', str(folder), '-FailLaunch', str(int(fail))],
                    capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
