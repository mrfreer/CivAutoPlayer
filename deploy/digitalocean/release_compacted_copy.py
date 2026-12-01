"""Reclaim only the redundant raw original, retaining verified archive and live DB."""
from contextlib import closing
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3


def sha(stream):
    h=hashlib.sha256()
    with stream:
        for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
    return h.hexdigest()


folder=Path('/var/lib/civcollector')
receipt=json.loads((folder/'compression-20261020.json').read_text())
original=folder/'collector.before-compression-20261020.sqlite'
archive=folder/'collector-before-compression-20261020.sqlite.gz'
live=folder/'collector.sqlite'
assert original.resolve().parent==folder and original!=live
assert str(original)==receipt['original'] and str(archive)==receipt['archive']
assert sha(original.open('rb'))==receipt['original_sha256']
assert sha(archive.open('rb'))==receipt['archive_sha256']
assert sha(gzip.open(archive,'rb'))==receipt['original_sha256']
with closing(sqlite3.connect(live.as_uri()+'?mode=ro',uri=True)) as db:
    assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    for table,count in receipt['counts'].items():
        assert table in ('workers','runs','events','enrollments')
        assert db.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]>=count
size=original.stat().st_size
original.unlink()
print(json.dumps(dict(reclaimed_bytes=size,free_bytes=shutil.disk_usage(folder).free,
                      original_archive_retained=str(archive)),indent=2))
