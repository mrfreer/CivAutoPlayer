"""Activate the small website DB only after the desktop full restore is verified."""
from contextlib import closing
import json,os,shutil,sqlite3,subprocess
from pathlib import Path
import telemetry_storage

stage=Path('/root/civ-deploy/local-archive-20261020')
folder=Path('/var/lib/civcollector');source=folder/'collector.sqlite'
receipt=json.loads((folder/'local-archive-transition-20261020.json').read_text())
local=json.loads((stage/'local-verification.json').read_text())
assert local['verified'] and local['logical']==receipt['logical']
assert local['archive_sha256']==receipt['archive_sha256']
assert telemetry_storage.fingerprint(source)==receipt['logical']
target=folder/'collector.summaries-20261020.sqlite'
original=folder/'collector.full-before-local-20261020.sqlite'
assert not original.exists()
with closing(sqlite3.connect(source)) as db:
    assert db.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()[0]==0
with closing(sqlite3.connect(target)) as db:
    assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
for name in ('telemetry_server.py','telemetry_storage.py','telemetry_project.html','telemetry_research.html'):
    shutil.copy2(stage/name,Path('/opt/civcollector')/name)
shutil.copy2(stage/'telemetry_uploader.py','/opt/civ-wine/telemetry_uploader.py')
drop=Path('/etc/systemd/system/civcollector.service.d');drop.mkdir(exist_ok=True)
(drop/'summary-mode.conf').write_text('[Service]\nEnvironment=TELEMETRY_SUMMARIES_ONLY=1\n')
uid,gid=source.stat().st_uid,source.stat().st_gid
target.chmod(0o600);os.chown(target,uid,gid)
for suffix in ('-wal','-shm'):
    side=Path(str(source)+suffix)
    if side.exists():
        assert suffix!='-wal' or side.stat().st_size==0
        side.unlink()
source.replace(original);target.replace(source)
subprocess.run(['systemctl','daemon-reload'],check=True)
subprocess.run(['systemctl','start','civcollector.service'],check=True)
print(json.dumps(dict(activated=True,full_records_restored_locally=receipt['logical']['counts'],website_database_bytes=source.stat().st_size,retained_original=str(original)),indent=2))
