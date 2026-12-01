"""Deploy the reviewed live-view files with website-source rollback on failure."""
import hashlib,json,shutil,subprocess,time,urllib.request
from pathlib import Path

STAGE=Path('/tmp/civ-live-stage')
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    manifest=json.loads((STAGE/'manifest.json').read_text())
    for name,sha in manifest['staged'].items():assert digest(STAGE/name)==sha,name
    for name,sha in manifest['baseline'].items():assert digest(Path('/opt/civcollector')/name)==sha,'Deployed website changed: '+name
    for name in ('telemetry_server.py','live_view.py','live_capture.py'):compile((STAGE/name).read_bytes(),name,'exec')
    backup=Path('/opt/civcollector')/('before-live-view-'+time.strftime('%Y%m%dT%H%M%SZ',time.gmtime()));backup.mkdir()
    targets={name:Path('/opt/civcollector')/name for name in ('telemetry_server.py','live_view.py','telemetry_watch.html','telemetry_project.html','telemetry_dashboard.html')}
    targets.update({'live_capture.py':Path('/opt/civ-wine/live_capture.py'),'civ-live-view.service':Path('/etc/systemd/system/civ-live-view.service')})
    existing=[]
    for name,target in targets.items():
        if target.exists():shutil.copy2(target,backup/name);existing.append(name)
    def call(*args):subprocess.run(args,check=True,timeout=35,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        for name,target in targets.items():
            temp=target.with_name(target.name+'.live-new');shutil.copyfile(STAGE/name,temp);temp.chmod(0o644);temp.replace(target)
        call('systemctl','daemon-reload');call('systemctl','enable','--now','civ-live-view')
        call('systemctl','restart','civcollector')
        for attempt in range(20):
            try:
                with urllib.request.urlopen('http://127.0.0.1:8765/health',timeout=3) as response:assert json.load(response)['status']=='ok'
                with urllib.request.urlopen('http://127.0.0.1:8765/watch',timeout=3) as response:assert b'Pause viewing' in response.read()
                break
            except (OSError,AssertionError):time.sleep(.5)
        else:raise RuntimeError('Website did not recover')
        call('systemctl','is-active','civcollector','civ-wine-worker','civ-live-view')
    except Exception:
        subprocess.run(['systemctl','disable','--now','civ-live-view'],capture_output=True)
        for name,target in targets.items():
            if name in existing:shutil.copy2(backup/name,target)
            else:target.unlink(missing_ok=True)
        subprocess.run(['systemctl','daemon-reload'],capture_output=True)
        subprocess.run(['systemctl','restart','civcollector'],capture_output=True)
        raise
    receipt=dict(deployed=True,backup=str(backup),files={str(target):digest(target) for target in targets.values()},game_worker_restarted=False)
    (backup/'deployment.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt,indent=2))
if __name__=='__main__':main()
