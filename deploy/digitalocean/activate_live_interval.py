"""Apply only the reviewed three-second live-feed change."""
import hashlib,json,shutil,subprocess,time,urllib.request
from pathlib import Path
stage=Path('/tmp/civ-live-3s')
targets={'live_view.py':Path('/opt/civcollector/live_view.py'),'telemetry_watch.html':Path('/opt/civcollector/telemetry_watch.html'),'live_capture.py':Path('/opt/civ-wine/live_capture.py')}
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
manifest=json.loads((stage/'manifest.json').read_text())
for name,path in targets.items():
    assert digest(path)==manifest['before'][name],name
    assert digest(stage/name)==manifest['after'][name],name
    if name.endswith('.py'):compile((stage/name).read_bytes(),name,'exec')
backup=Path('/opt/civcollector')/('before-live-3s-'+time.strftime('%Y%m%dT%H%M%SZ',time.gmtime()));backup.mkdir()
for name,path in targets.items():shutil.copy2(path,backup/name)
def restart():subprocess.run(['systemctl','restart','civ-live-view','civcollector'],check=True,timeout=35)
try:
    for name,path in targets.items():
        temp=path.with_suffix('.new');shutil.copyfile(stage/name,temp);temp.chmod(0o644);temp.replace(path)
    restart()
    for attempt in range(20):
        try:
            with urllib.request.urlopen('http://127.0.0.1:8765/api/v1/live',timeout=3) as r:assert json.load(r)['refresh_seconds']==3
            break
        except (OSError,AssertionError):time.sleep(.5)
    else:raise RuntimeError('Three-second feed not ready')
except Exception:
    for name,path in targets.items():shutil.copy2(backup/name,path)
    restart();raise
print(json.dumps(dict(deployed=True,refresh_seconds=3,backup=str(backup),game_worker_restarted=False)))
