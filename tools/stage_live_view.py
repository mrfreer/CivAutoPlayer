"""Prepare the exact reviewed website update, with baseline hashes."""
from pathlib import Path
import hashlib,json,shutil,difflib
ROOT=Path(__file__).resolve().parents[1]
stage=ROOT/'build/live-view-stage';stage.mkdir(exist_ok=True)
names=('telemetry_server.py','live_view.py','telemetry_watch.html','telemetry_project.html','telemetry_dashboard.html')
for name in names:shutil.copyfile(ROOT/name,stage/name)
for name in ('live_capture.py','civ-live-view.service','activate_live_view.py'):shutil.copyfile(ROOT/'deploy/digitalocean'/name,stage/name)
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
baseline=ROOT/'build/live-view-remote-baseline'
# The desktop accepts an additional personality; this website task must not
# silently deploy that unrelated ingestion-schema difference.
server=(baseline/'telemetry_server.py').read_text()
local=(ROOT/'telemetry_server.py').read_text()
start=local.index("        route=self.path.partition('?')[0]")
end=local.index("        if self.path=='/api/v1/project-summary'",start)
server=server.replace('    def do_GET(self):\n','    def do_GET(self):\n'+local[start:end],1)
(stage/'telemetry_server.py').write_text(server,encoding='utf-8')
manifest=dict(staged={p.name:digest(p) for p in stage.iterdir() if p.is_file() and p.name!='manifest.json'},
    baseline={p.name:digest(p) for p in baseline.iterdir() if p.is_file()})
(stage/'manifest.json').write_text(json.dumps(manifest,indent=2))
for name in manifest['baseline']:
    print(''.join(difflib.unified_diff((baseline/name).read_text().splitlines(True),(stage/name).read_text().splitlines(True),fromfile='server/'+name,tofile='staged/'+name)))
