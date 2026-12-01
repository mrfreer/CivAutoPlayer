"""Offline, verified database swap. Run with collector stopped; retains raw original."""
from contextlib import closing
from datetime import datetime, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3

import telemetry_storage
import telemetry_server


def digest_file(path, compressed=False):
    digest=hashlib.sha256()
    with (gzip.open(path,'rb') if compressed else Path(path).open('rb')) as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):
            digest.update(block)
    return digest.hexdigest()


def main():
    folder=Path('/var/lib/civcollector')
    source=folder/'collector.sqlite'
    stamp='20261020'
    archive=folder/f'collector-before-compression-{stamp}.sqlite.gz'
    target=folder/f'collector.compressed-{stamp}.sqlite'
    original=folder/f'collector.before-compression-{stamp}.sqlite'
    receipt=folder/f'compression-{stamp}.json'
    if any(p.exists() for p in (archive,target,original,receipt)):
        raise SystemExit('Migration artifacts already exist; inspect before retrying')
    if shutil.disk_usage(folder).free<300*1024*1024:
        raise SystemExit('Need at least 300 MiB temporary free space')
    with closing(sqlite3.connect(source)) as db:
        checkpoint=db.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()
        if checkpoint[0]!=0 or db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
            raise SystemExit('Source checkpoint or integrity check failed')
    original_sha=digest_file(source)
    with source.open('rb') as src, archive.open('xb') as raw:
        os.chmod(archive,0o600)
        with gzip.GzipFile(fileobj=raw,mode='wb',compresslevel=3,mtime=0) as dst:
            shutil.copyfileobj(src,dst,1024*1024)
    if digest_file(archive,compressed=True)!=original_sha:
        raise SystemExit('Original archive verification failed')
    report=telemetry_storage.compact(source,target)
    before=telemetry_server.dashboard(source);after=telemetry_server.dashboard(target)
    run_key=lambda r:(r['worker'],r['run_id'])
    worker_key=lambda r:r['id']
    if (sorted(before['runs'],key=run_key)!=sorted(after['runs'],key=run_key)
            or sorted(before['workers'],key=worker_key)!=sorted(after['workers'],key=worker_key)):
        raise SystemExit('Dashboard records differ; do not swap')
    report.update(original_sha256=original_sha,archive_sha256=digest_file(archive),
        archive=str(archive),original=str(original),
        verified_at=datetime.now(timezone.utc).isoformat())
    target.chmod(source.stat().st_mode & 0o777)
    os.chown(target,source.stat().st_uid,source.stat().st_gid)
    # All SQLite connections are closed, the collector is stopped, and the
    # checkpoint above removed pending WAL contents before this atomic swap.
    for suffix in ('-wal','-shm'):
        sidecar=Path(str(source)+suffix)
        if sidecar.exists():
            if suffix=='-wal' and sidecar.stat().st_size:
                raise SystemExit('Source WAL changed; collector must remain stopped')
            sidecar.unlink()
    source.replace(original)
    target.replace(source)
    receipt.write_text(json.dumps(report,indent=2)+'\n')
    receipt.chmod(0o600)
    print(json.dumps(report,indent=2),flush=True)


if __name__=='__main__':main()
