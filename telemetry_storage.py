"""Create a verified, losslessly compressed copy; never replace the source."""
import argparse
from contextlib import closing
import hashlib
import gzip
import json
import os
from pathlib import Path
import sqlite3
import shutil

import telemetry_server as server

TABLES = (('workers', 'id'), ('runs', 'worker,id'),
          ('events', 'worker,run,sequence'), ('enrollments', 'token_hash'))
ARCHIVE_FORMAT = 'civcollector-logical-v1'


def read_archive(path, on_row=None):
    """Verify a portable logical archive, optionally restoring each row."""
    digest=hashlib.sha256();counts={};table=None;index=-1;finished=False
    with gzip.open(path,'rt',encoding='utf-8') as stream:
        if json.loads(next(stream))!={'format':ARCHIVE_FORMAT}:
            raise ValueError('Unknown backup format')
        for line in stream:
            item=json.loads(line)
            if finished:raise ValueError('Records after backup footer')
            if 'table' in item:
                index+=1
                if index>=len(TABLES) or item!={'table':TABLES[index][0]}:
                    raise ValueError('Unexpected backup table order')
                table=item['table'];counts[table]=0;digest.update((table+'\n').encode())
            elif 'row' in item and table is not None:
                row=item['row']
                if not isinstance(row,list):raise ValueError('Invalid backup row')
                digest.update((server.encoded(row)+'\n').encode());counts[table]+=1
                if on_row:on_row(table,row)
            elif 'sha256' in item:
                if index!=len(TABLES)-1 or item!={'sha256':digest.hexdigest(),'counts':counts}:
                    raise ValueError('Backup checksum mismatch')
                finished=True
            else:raise ValueError('Invalid backup record')
    if not finished:raise ValueError('Backup has no verified footer')
    return dict(sha256=digest.hexdigest(),counts=counts)


def archive_database(source, target, reserve_bytes=512*1024*1024):
    """Stream one consistent snapshot to gzip without a full temporary SQLite copy."""
    source,target=Path(source).resolve(),Path(target).resolve()
    digest=hashlib.sha256();counts={}
    if shutil.disk_usage(target.parent).free<reserve_bytes+16*1024*1024:
        raise ValueError('Insufficient disk reserve for backup')
    with target.open('xb') as raw:
        os.chmod(target,0o600)
        try:
            with gzip.GzipFile(fileobj=raw,mode='wb',compresslevel=3,mtime=0) as zipped:
                def write(item):zipped.write((server.encoded(item)+'\n').encode())
                write({'format':ARCHIVE_FORMAT})
                with closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)) as db:
                    db.execute('BEGIN')
                    for table,order in TABLES:
                        counts[table]=0;digest.update((table+'\n').encode())
                        write({'table':table})
                        for row in db.execute(f'SELECT * FROM {table} ORDER BY {order}'):
                            if table=='events':row=(*row[:3],server.event_json(row[3]))
                            digest.update((server.encoded(row)+'\n').encode());counts[table]+=1
                            write({'row':row})
                            if counts[table]%1000==0 and shutil.disk_usage(target.parent).free<reserve_bytes:
                                raise ValueError('Backup stopped to preserve free-space reserve')
                write({'sha256':digest.hexdigest(),'counts':counts})
        except Exception:
            raw.close();target.unlink()
            raise
    report=read_archive(target)
    if report!={'sha256':digest.hexdigest(),'counts':counts}:
        raise ValueError('Backup verification failed')
    return report


def restore_archive(source,target):
    """Restore into a new database; the source archive remains untouched."""
    target=Path(target)
    if target.exists():raise ValueError('Restore destination already exists')
    server.initialize(target);os.chmod(target,0o600)
    with closing(sqlite3.connect(target)) as db:db.execute('PRAGMA journal_mode=DELETE')
    with server.connect(target) as db:
        def insert(table,row):
            if table=='events':row=(*row[:3],server.store_payload(row[3]))
            db.execute(f'INSERT INTO {table} VALUES({",".join("?" for _ in row)})',row)
        report=read_archive(source,insert)
    if fingerprint(target)!=report:raise ValueError('Restored database differs from archive')
    with closing(sqlite3.connect(target)) as db:
        if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('Restore integrity check failed')
        db.execute('PRAGMA journal_mode=WAL')
    return report


def fingerprint(database):
    digest = hashlib.sha256(); counts = {}
    with closing(sqlite3.connect(Path(database).resolve().as_uri()+'?mode=ro', uri=True)) as db:
        db.execute('BEGIN')
        for table, order in TABLES:
            counts[table] = 0
            digest.update((table+'\n').encode())
            for row in db.execute(f'SELECT * FROM {table} ORDER BY {order}'):
                if table == 'events':
                    row = (*row[:3], server.event_json(row[3]))
                digest.update((server.encoded(row)+'\n').encode())
                counts[table] += 1
    return dict(sha256=digest.hexdigest(), counts=counts)


def compact(source, target):
    source, target = Path(source).resolve(), Path(target).resolve()
    if not source.is_file() or target.exists() or source == target:
        raise ValueError('Require existing source and a new destination')
    # The operator pauses the collector during deployment. A consistent read
    # transaction additionally protects each source scan from concurrent writes.
    before = fingerprint(source)
    server.initialize(target)
    os.chmod(target, 0o600)
    # Avoid temporarily holding both a full new database and its WAL on an
    # almost-full server. This destination is not served until verification.
    with closing(sqlite3.connect(target)) as dst:
        dst.execute('PRAGMA journal_mode=DELETE')
    with closing(sqlite3.connect(source.as_uri()+'?mode=ro', uri=True)) as src:
        src.execute('BEGIN')
        with server.connect(target) as dst:
            for table, order in TABLES:
                pending=[]
                for row in src.execute(f'SELECT * FROM {table} ORDER BY {order}'):
                    if table=='events':
                        row=(*row[:3],server.store_payload(server.event_json(row[3])))
                    pending.append(row)
                    if len(pending)>=1000:
                        dst.executemany(f'INSERT INTO {table} VALUES({",".join("?" for _ in row)})',pending)
                        pending=[]
                if pending:
                    dst.executemany(f'INSERT INTO {table} VALUES({",".join("?" for _ in pending[0])})',pending)
        with closing(sqlite3.connect(target)) as dst:
            if dst.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
                raise ValueError('Compressed copy failed integrity check')
            dst.execute('PRAGMA journal_mode=WAL')
    after=fingerprint(target)
    if before != after or fingerprint(source) != before:
        raise ValueError('Logical records differ or source changed; do not deploy this copy')
    return dict(source_bytes=source.stat().st_size,target_bytes=target.stat().st_size,
                logical_sha256=before['sha256'],counts=before['counts'])


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source',type=Path);ap.add_argument('target',type=Path)
    args=ap.parse_args()
    print(json.dumps(compact(args.source,args.target),indent=2),flush=True)
