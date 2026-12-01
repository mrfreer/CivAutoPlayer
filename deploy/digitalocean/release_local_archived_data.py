"""Remove fixed redundant server copies only after verified local receipts match."""
import hashlib,json,shutil
from pathlib import Path
import telemetry_storage

stage=Path('/root/civ-deploy/local-archive-20261020')
local=json.loads((stage/'local-verification.json').read_text())
history=json.loads((stage/'historical-verification.json').read_text())
pre=json.loads((stage/'pre-compression-local-verification.json').read_text())
folder=Path('/var/lib/civcollector')
original=folder/'collector.full-before-local-20261020.sqlite'
assert local['verified'] and telemetry_storage.fingerprint(original)==local['logical']
remove=[original]
def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1048576),b''):h.update(block)
    return h.hexdigest()
for name in ('collector-20261018.sqlite','collector-20261019.sqlite'):
    path=Path('/var/backups/civcollector')/name
    assert digest(path)==history[name]['sha256']
    remove.append(path)
path=folder/'before-local-archive-20261020.jsonl.gz'
assert digest(path)==local['archive_sha256'];remove.append(path)
path=folder/'collector-before-compression-20261020.sqlite.gz'
assert pre['verified'] and digest(path)==pre['archive_sha256'];remove.append(path)
# Verify the outgoing full daily snapshot before the backup job replaces it
# with a small summary snapshot under its normal same-day rotation.
path=Path('/var/backups/civcollector/collector-20261020.jsonl.gz')
assert digest(path)==history[path.name]['sha256']
total=sum(p.stat().st_size for p in remove)
for path in remove:path.unlink()
print(json.dumps(dict(reclaimed_bytes=total,free_bytes=shutil.disk_usage(folder).free,
                      all_removed_copies_verified_locally=True),indent=2))
