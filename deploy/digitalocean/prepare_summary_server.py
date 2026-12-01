"""Offline preparation only; the full database remains untouched until local verification."""
import hashlib,json
from pathlib import Path
import telemetry_storage
import summary_storage

folder=Path('/var/lib/civcollector')
archive=folder/'before-local-archive-20261020.jsonl.gz'
target=folder/'collector.summaries-20261020.sqlite'
source=folder/'collector.sqlite'
report=telemetry_storage.archive_database(source,archive)
copy=summary_storage.create(source,target)
assert telemetry_storage.fingerprint(source)==report
result=dict(logical=report,summary_copy=copy,archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest())
(folder/'local-archive-transition-20261020.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result,indent=2),flush=True)
