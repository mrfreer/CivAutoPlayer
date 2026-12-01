"""Exercise the real launcher with process creation intercepted (no game starts)."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class AutoplayEnvironmentTests(unittest.TestCase):
    def test_child_policy_and_caller_restoration_on_success_and_failure(self):
        root=Path(__file__).parent
        for fail in (False,True):
            with self.subTest(launch_fails=fail),tempfile.TemporaryDirectory(dir=root/'build') as tmp:
                folder=Path(tmp);(folder/'build').mkdir();package=folder/'package';package.mkdir()
                exe=package/'Civ Auto Player.exe';exe.write_bytes(b'test fixture, not executable')
                (package/'package-manifest.json').write_text(json.dumps({'sha256':{exe.name:hashlib.sha256(exe.read_bytes()).hexdigest()}}))
                (folder/'build/roster-followthrough-candidate.json').write_text(json.dumps({'folder':str(package),'version':'test'}))
                shutil.copyfile(root/'Start Autoplay.ps1',folder/'Start Autoplay.ps1')
                harness=folder/'check.ps1'
                harness.write_text(r'''
param([string]$Root, [int]$FailLaunch)
$ErrorActionPreference='Stop'
Import-Module (Join-Path $PSHOME 'Modules/Microsoft.PowerShell.Utility/Microsoft.PowerShell.Utility.psd1')
$expected=@{CIV_ATTACK_ON_ARRIVAL='1';CIV_ESCORT_COORDINATION='1';CIV_PRODUCTION_REFLECTION='1';CIV_CAPITAL_GROWTH='0';CIV_CAMPAIGN_TRACE='0';OPENBLAS_NUM_THREADS='1'}
foreach($name in $expected.Keys){[Environment]::SetEnvironmentVariable($name,'inherited-conflict','Process')}
[Environment]::SetEnvironmentVariable('CIV_CAMPAIGN_TRACE',$null,'Process')
$global:autoplayTestCalled=$false
function Start-Process {
    $global:autoplayTestCalled=$true
    foreach($name in $expected.Keys){
        if([Environment]::GetEnvironmentVariable($name,'Process') -ne $expected[$name]){throw "Wrong child value: $name"}
    }
    if($FailLaunch){throw 'simulated launch failure'}
    return [pscustomobject]@{Id=123}
}
try {
    & (Join-Path $Root 'Start Autoplay.ps1') -BotProfile army-aggressive | Out-Null
    if($FailLaunch){throw 'Expected launch failure'}
} catch {
    if(-not $FailLaunch -or $_.Exception.Message -ne 'simulated launch failure'){throw}
}
if(-not $global:autoplayTestCalled){throw 'Process launch not reached'}
foreach($name in $expected.Keys){
    $prior=if($name -eq 'CIV_CAMPAIGN_TRACE'){$null}else{'inherited-conflict'}
    if([Environment]::GetEnvironmentVariable($name,'Process') -ne $prior){throw "Caller not restored: $name"}
}
$receipt=Join-Path $Root 'build/autoplay-session.json'
if($FailLaunch){if(Test-Path $receipt){throw 'Wrote success receipt after failure'}}else{
    $saved=Get-Content $receipt -Raw | ConvertFrom-Json
    foreach($name in $expected.Keys){if($saved.environment.$name -ne $expected[$name]){throw "Receipt mismatch: $name"}}
    if($saved.profile -ne 'army-aggressive' -or $saved.release -ne 'test'){throw 'Receipt missing identity'}
}
''',encoding='utf-8')
                result=subprocess.run(['powershell','-NoProfile','-ExecutionPolicy','Bypass','-File',str(harness),
                                       '-Root',str(folder),'-FailLaunch',str(int(fail))],capture_output=True,text=True)
                self.assertEqual(result.returncode,0,result.stdout+result.stderr)


if __name__=='__main__':unittest.main()
