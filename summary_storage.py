"""Build a small summary database from a full collector after it is archived locally."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import telemetry_server as server


def create(source,target):
    source,target=Path(source),Path(target)
    if target.exists():raise ValueError('Destination already exists')
    server.initialize(target)
    with closing(sqlite3.connect(target)) as db:db.execute('PRAGMA journal_mode=DELETE')
    with server.connect(source) as src, server.connect(target) as dst:
        src.execute('BEGIN')
        for table in ('workers','runs','enrollments'):
            for row in src.execute('SELECT * FROM '+table):
                dst.execute(f'INSERT INTO {table} VALUES({",".join("?" for _ in row)})',row)
        for worker,run in src.execute('SELECT worker,id FROM runs'):
            row=src.execute('SELECT payload FROM events WHERE worker=? AND run=? ORDER BY sequence DESC LIMIT 1',(worker,run)).fetchone()
            if row:
                event=json.loads(server.event_json(row[0]))
                slim={k:event[k] for k in ('run_id','sequence','type','turn') if k in event}
                dst.execute('INSERT INTO events VALUES(?,?,?,?)',(worker,run,event['sequence'],server.encoded(slim)))
            row=src.execute("SELECT payload FROM events WHERE worker=? AND run=? AND json_extract(event_json(payload),'$.type')='comparison_start_verified' ORDER BY sequence LIMIT 1",(worker,run)).fetchone()
            if row:
                event=json.loads(server.event_json(row[0]));event=dict(run_id=run,sequence=-1,type='comparison_start_verified',state_sha256=event.get('state_sha256'))
                dst.execute('INSERT OR REPLACE INTO events VALUES(?,?,?,?)',(worker,run,-1,server.encoded(event)))
    before=server.dashboard(source);after=server.dashboard(target)
    key=lambda r:(r['worker'],r['run_id'])
    if sorted(before['runs'],key=key)!=sorted(after['runs'],key=key):raise ValueError('Dashboard results differ')
    with closing(sqlite3.connect(target)) as db:
        db.execute('PRAGMA wal_checkpoint(TRUNCATE)')
        if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('Integrity check failed')
    return dict(runs=len(before['runs']),source_bytes=source.stat().st_size,target_bytes=target.stat().st_size)
