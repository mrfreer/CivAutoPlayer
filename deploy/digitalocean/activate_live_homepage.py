"""Replace only the homepage after checking deployed and staged hashes."""
from pathlib import Path
import hashlib,json,time

stage=Path('/tmp/civ-live-homepage');manifest=json.loads((stage/'manifest.json').read_text())
target=Path('/opt/civcollector/telemetry_project.html');source=stage/'telemetry_project.html'
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
assert digest(target)==manifest['before'],'Homepage changed since review'
assert digest(source)==manifest['after'],'Staged homepage differs'
backup=target.with_name('telemetry_project.before-live-homepage-'+time.strftime('%Y%m%dT%H%M%SZ',time.gmtime())+'.html')
backup.write_bytes(target.read_bytes());backup.chmod(0o644)
temporary=target.with_suffix('.new');temporary.write_bytes(source.read_bytes());temporary.chmod(0o644);temporary.replace(target)
print(json.dumps(dict(deployed=True,backup=str(backup),sha256=digest(target),services_restarted=False)))
