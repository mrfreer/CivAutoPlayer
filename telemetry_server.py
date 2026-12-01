"""Local HTTP collector. Put an HTTPS reverse proxy in front for remote workers."""
import argparse
from contextlib import contextmanager
import hashlib
import gzip
import io
import json
import math
from pathlib import Path
import re
import secrets
import os
import shutil
import sqlite3
import socket
import time
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_BODY = 2 * 1024 * 1024
ID = re.compile(r'^[A-Za-z0-9_-]{1,96}$')
PROFILES = {'standard','army-aggressive','builder','balanced','science','surprise-attack','unknown'}
PAYLOAD_MAGIC = b'CIVZ1\x00'


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def store_payload(text):
    """Lossless event storage; small records may remain ordinary JSON text."""
    raw = text.encode('utf-8')
    if len(raw) >= 256:
        packed = PAYLOAD_MAGIC + zlib.compress(raw, 3)
        if len(packed) < len(raw):
            return packed
    return text


def event_json(value):
    """Read both historical TEXT events and versioned compressed BLOB events."""
    if isinstance(value, str):
        return value
    if isinstance(value, bytes) and value.startswith(PAYLOAD_MAGIC):
        return zlib.decompress(value[len(PAYLOAD_MAGIC):]).decode('utf-8')
    raise ValueError('Unknown stored event format')


@contextmanager
def connect(path):
    db=sqlite3.connect(path,timeout=20)
    db.create_function('event_json', 1, event_json, deterministic=True)
    db.execute('PRAGMA foreign_keys=ON')
    try:
        with db:
            yield db
    finally:
        db.close()


def initialize(path):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    with connect(path) as db:
        db.executescript('''
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS workers (
          id TEXT PRIMARY KEY, token_hash TEXT UNIQUE NOT NULL, role TEXT NOT NULL,
          revoked INTEGER DEFAULT 0, last_seen REAL, heartbeat TEXT);
        CREATE TABLE IF NOT EXISTS runs (
          worker TEXT NOT NULL REFERENCES workers(id), id TEXT NOT NULL,
          profile TEXT NOT NULL, metadata TEXT NOT NULL, summary TEXT,
          received REAL NOT NULL, PRIMARY KEY(worker,id));
        CREATE TABLE IF NOT EXISTS events (
          worker TEXT NOT NULL, run TEXT NOT NULL, sequence INTEGER NOT NULL,
          payload TEXT NOT NULL, PRIMARY KEY(worker,run,sequence),
          FOREIGN KEY(worker,run) REFERENCES runs(worker,id));
        CREATE TABLE IF NOT EXISTS enrollments (
          token_hash TEXT PRIMARY KEY, worker TEXT UNIQUE NOT NULL,
          expires REAL NOT NULL, used REAL);
        ''')


def enrollment(path,worker):
    if not isinstance(worker,str) or not ID.fullmatch(worker): raise ValueError('Invalid computer ID')
    code=secrets.token_urlsafe(24);expires=time.time()+900
    with connect(path) as db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute('SELECT 1 FROM workers WHERE id=?',(worker,)).fetchone():
            raise ValueError('Computer ID already registered')
        db.execute('DELETE FROM enrollments WHERE worker=?',(worker,))
        db.execute('INSERT INTO enrollments VALUES(?,?,?,NULL)',
                   (hashlib.sha256(code.encode()).hexdigest(),worker,expires))
    return dict(enrollment_code=code,worker_id=worker,expires_at=expires)


def redeem(path,code):
    if not isinstance(code,str) or not 20<=len(code)<=128:raise ValueError('Invalid enrollment code')
    digest=hashlib.sha256(code.encode()).hexdigest()
    with connect(path) as db:
        db.execute('BEGIN IMMEDIATE')
        row=db.execute('SELECT worker,expires,used FROM enrollments WHERE token_hash=?',(digest,)).fetchone()
        if not row or row[1]<time.time() or row[2] is not None:raise ValueError('Code expired or used')
        token=secrets.token_urlsafe(32)
        db.execute('INSERT INTO workers(id,token_hash,role) VALUES(?,?,?)',
                   (row[0],hashlib.sha256(token.encode()).hexdigest(),'worker'))
        db.execute('UPDATE enrollments SET used=? WHERE token_hash=?',(time.time(),digest))
    return dict(worker_id=row[0],token=token,role='worker')


def provision(path, worker, role, credential):
    if not ID.fullmatch(worker): raise ValueError('Invalid worker ID')
    if Path(credential).exists(): raise ValueError('Credential file already exists')
    token=secrets.token_urlsafe(32)
    with connect(path) as db:
        db.execute('INSERT INTO workers(id,token_hash,role) VALUES(?,?,?)',
                   (worker,hashlib.sha256(token.encode()).hexdigest(),role))
    with Path(credential).open('x',encoding='utf-8') as stream:
        json.dump(dict(worker_id=worker,token=token,role=role),stream)


def validate(body):
    if not isinstance(body,dict): raise ValueError('Expected JSON object')
    run=body.get('run_id','')
    if not isinstance(run,str) or not ID.fullmatch(run): raise ValueError('Invalid run ID')
    meta=body.get('metadata')
    if not isinstance(meta,dict) or meta.get('run_id')!=run: raise ValueError('Metadata run ID mismatch')
    if meta.get('bot_profile','unknown') not in PROFILES: raise ValueError('Unknown bot profile')
    if meta.get('split','unknown') not in ('train','eval','unknown'): raise ValueError('Invalid split')
    if not isinstance(meta.get('code',{}),dict): raise ValueError('Invalid code identity')
    rows=body.get('events',[])
    if not isinstance(rows,list) or len(rows)>256: raise ValueError('At most 256 events per upload')
    for row in rows:
        if not isinstance(row,dict) or row.get('run_id')!=run: raise ValueError('Event run ID mismatch')
        seq=row.get('sequence')
        if type(seq) is not int or seq<0 or seq>10000000: raise ValueError('Invalid event sequence')
        if not isinstance(row.get('type'),str) or len(row['type'])>100: raise ValueError('Invalid event type')
    summary=body.get('summary')
    if summary is not None:
        if not isinstance(summary,dict) or summary.get('run_id')!=run: raise ValueError('Summary run ID mismatch')
        if not isinstance(summary.get('outcome',{}),dict) or not isinstance(summary.get('counts',{}),dict):
            raise ValueError('Invalid summary classification/counts')
        for key in ('completed_turns','max_cities','wall_seconds'):
            v=summary.get(key,0)
            if type(v) not in (int,float) or not math.isfinite(v) or v<0: raise ValueError('Invalid summary metrics')
    encoded(body)  # reject NaN / infinity, including nested fields
    return run,meta,rows,summary


def ingest(path, worker, body):
    run,meta,rows,summary=validate(body)
    with connect(path) as db:
        db.execute('BEGIN IMMEDIATE')
        previous=db.execute('SELECT metadata,summary FROM runs WHERE worker=? AND id=?',(worker,run)).fetchone()
        if previous and previous[0]!=encoded(meta): raise ValueError('Conflicting metadata')
        if not previous:
            db.execute('INSERT INTO runs VALUES(?,?,?,?,?,?)',
                       (worker,run,meta.get('bot_profile','unknown'),encoded(meta),None,time.time()))
        maximum=db.execute('SELECT MAX(sequence) FROM events WHERE worker=? AND run=?',(worker,run)).fetchone()[0]
        next_sequence=0 if maximum is None else maximum+1
        for row in rows:
            seq=row['sequence'];payload=encoded(row)
            if seq<next_sequence:
                old=db.execute('SELECT payload FROM events WHERE worker=? AND run=? AND sequence=?',(worker,run,seq)).fetchone()
                if not old or event_json(old[0])!=payload: raise ValueError('Conflicting event retry')
            elif seq==next_sequence:
                if previous and previous[1] is not None: raise ValueError('Run already finalized')
                db.execute('INSERT INTO events VALUES(?,?,?,?)',(worker,run,seq,store_payload(payload)));next_sequence+=1
            else: raise ValueError('Event sequence gap')
        if summary is not None:
            last=db.execute('SELECT payload FROM events WHERE worker=? AND run=? ORDER BY sequence DESC LIMIT 1',(worker,run)).fetchone()
            if not last or json.loads(event_json(last[0]))['type']!='run_finished': raise ValueError('Missing final event')
            if previous and previous[1] is not None and previous[1]!=encoded(summary): raise ValueError('Conflicting summary')
            db.execute('UPDATE runs SET summary=? WHERE worker=? AND id=?',(encoded(summary),worker,run))
        db.execute('UPDATE workers SET last_seen=? WHERE id=?',(time.time(),worker))
    return dict(accepted=True,next_sequence=next_sequence,finished=summary is not None)


def ingest_summary(path, worker, body):
    """Keep metadata, final metrics and at most two small progress/evidence rows."""
    run,meta,_,summary=validate(dict(body,events=[]))
    progress=body.get('progress',{})
    if not isinstance(progress,dict):raise ValueError('Invalid progress')
    seq=progress.get('sequence',-1);kind=progress.get('type','run_started');turn=progress.get('turn')
    if type(seq) is not int or not -1<=seq<=10000000:raise ValueError('Invalid sequence')
    if not isinstance(kind,str) or len(kind)>100:raise ValueError('Invalid progress type')
    if turn is not None and (type(turn) is not int or turn<0):raise ValueError('Invalid turn')
    evidence=body.get('comparison_state_sha256')
    if evidence is not None and (not isinstance(evidence,str) or len(evidence)>128):raise ValueError('Invalid evidence')
    if summary is not None and kind!='run_finished':raise ValueError('Missing final progress')
    with connect(path) as db:
        db.execute('BEGIN IMMEDIATE')
        old=db.execute('SELECT metadata,summary FROM runs WHERE worker=? AND id=?',(worker,run)).fetchone()
        if old and old[0]!=encoded(meta):raise ValueError('Conflicting metadata')
        if old and old[1] is not None and summary is not None and old[1]!=encoded(summary):
            raise ValueError('Conflicting summary')
        if not old:db.execute('INSERT INTO runs VALUES(?,?,?,?,?,?)',(worker,run,meta.get('bot_profile','unknown'),encoded(meta),None,time.time()))
        last=db.execute('SELECT sequence FROM events WHERE worker=? AND run=? AND sequence>=0 ORDER BY sequence DESC LIMIT 1',(worker,run)).fetchone()
        if seq>=0 and (last is None or seq>=last[0]) and not (old and old[1] is not None and summary is None):
            db.execute('DELETE FROM events WHERE worker=? AND run=? AND sequence>=0',(worker,run))
            slim=dict(run_id=run,sequence=seq,type=kind,turn=turn)
            db.execute('INSERT INTO events VALUES(?,?,?,?)',(worker,run,seq,encoded(slim)))
        if evidence is not None:
            existing=db.execute('SELECT payload FROM events WHERE worker=? AND run=? AND sequence=-1',(worker,run)).fetchone()
            slim=dict(run_id=run,sequence=-1,type='comparison_start_verified',state_sha256=evidence)
            if existing and json.loads(event_json(existing[0])).get('state_sha256')!=evidence:
                raise ValueError('Conflicting comparison evidence')
            db.execute('INSERT OR REPLACE INTO events VALUES(?,?,?,?)',(worker,run,-1,encoded(slim)))
        if summary is not None:db.execute('UPDATE runs SET summary=? WHERE worker=? AND id=?',(encoded(summary),worker,run))
        db.execute('UPDATE workers SET last_seen=? WHERE id=?',(time.time(),worker))
        maximum=db.execute('SELECT MAX(sequence) FROM events WHERE worker=? AND run=?',(worker,run)).fetchone()[0]
    return dict(accepted=True,finished=summary is not None,next_sequence=(maximum or 0)+1,
                storage_mode='summaries',raw_events_stored=False)


def public_summary(path):
    profiles={p:dict(runs=0,finished=0,defeats=0,longest_turns=0,max_cities=0) for p in sorted(PROFILES-{'unknown','standard'})}
    with connect(path) as db:
        for profile,text in db.execute('SELECT profile,summary FROM runs'):
            if profile not in profiles:continue
            p=profiles[profile];p['runs']+=1
            if text:
                s=json.loads(text);p['finished']+=1
                p['defeats']+=s.get('outcome',{}).get('outcome')=='confirmed_defeat'
                p['longest_turns']=max(p['longest_turns'],s.get('completed_turns',0))
                p['max_cities']=max(p['max_cities'],s.get('max_cities',0))
    return dict(profiles=profiles,server_time=time.time(),collection_mode='summaries',
                note='Independent starts do not establish a better personality. Technical stops are not defeats.')


def dashboard(path):
    with connect(path) as db:
        workers=[dict(id=r[0],last_seen=r[1],revoked=bool(r[2]),heartbeat=json.loads(r[3]) if r[3] else None)
                 for r in db.execute("SELECT id,last_seen,revoked,heartbeat FROM workers WHERE role='worker'")]
        runs=[]
        for w,r,p,m,s in db.execute('SELECT worker,id,profile,metadata,summary FROM runs ORDER BY received DESC'):
            meta=json.loads(m);summary=json.loads(s) if s else None
            last=db.execute('SELECT payload FROM events WHERE worker=? AND run=? ORDER BY sequence DESC LIMIT 1',(w,r)).fetchone()
            last=json.loads(event_json(last[0])) if last else {}
            comparison=meta.get('comparison',{})
            if not isinstance(comparison,dict):comparison={}
            verified=None
            if comparison:
                evidence=db.execute("SELECT payload FROM events WHERE worker=? AND run=? AND json_extract(event_json(payload),'$.type')='comparison_start_verified' ORDER BY sequence LIMIT 1",(w,r)).fetchone()
                if evidence:verified=json.loads(event_json(evidence[0])).get('state_sha256')
            runs.append(dict(worker=w,run_id=r,profile=p,split=meta.get('split','unknown'),
                             code_id=meta.get('code',{}).get('id'),summary=summary,
                             comparison=comparison,comparison_state_sha256=verified,
                             latest_event=last.get('type'),latest_turn=last.get('turn')))
    return dict(workers=workers,runs=runs,server_time=time.time())


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass  # Never log Authorization headers or uploaded records.

    def respond(self,status,value,html=False):
        data=value.encode() if html else encoded(value).encode()
        self.send_response(status)
        self.send_header('Content-Type','text/html; charset=utf-8' if html else 'application/json')
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'")
        self.end_headers();self.wfile.write(data)

    def authenticate(self,role):
        auth=self.headers.get('Authorization','')
        if not auth.startswith('Bearer ') or len(auth)>256:return None
        digest=hashlib.sha256(auth[7:].encode()).hexdigest()
        with connect(self.server.database) as db:
            row=db.execute('SELECT id,role FROM workers WHERE token_hash=? AND revoked=0',(digest,)).fetchone()
        return row[0] if row and row[1]==role else None

    def do_GET(self):
        route=self.path.partition('?')[0]
        if route=='/watch':
            return self.respond(200,Path(__file__).with_name('telemetry_watch.html').read_text(encoding='utf-8'),True)
        if route in ('/api/v1/live','/api/v1/live/frame'):
            import live_view
            if route=='/api/v1/live':return self.respond(200,live_view.status())
            data=live_view.frame()
            if data is None:return self.respond(503,dict(error='Game frame temporarily unavailable'))
            self.send_response(200)
            self.send_header('Content-Type','image/png')
            self.send_header('Content-Length',str(len(data)))
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.end_headers()
            try:self.wfile.write(data)
            except (BrokenPipeError,ConnectionResetError):pass
            return
        if self.path=='/api/v1/project-summary':return self.respond(200,public_summary(self.server.database))
        if self.path=='/research':
            return self.respond(200,Path(__file__).with_name('telemetry_research.html').read_text(encoding='utf-8'),True)
        if self.path=='/api/v1/remote-worker':
            if not self.authenticate('admin'):return self.respond(401,dict(error='Admin credential required'))
            return self.remote_control('status')
        if self.path=='/' and os.environ.get('TELEMETRY_SUMMARIES_ONLY')=='1':
            return self.respond(200,Path(__file__).with_name('telemetry_project.html').read_text(encoding='utf-8'),True)
        if self.path in ('/','/dashboard'):
            return self.respond(200,Path(__file__).with_name('telemetry_dashboard.html').read_text(encoding='utf-8'),True)
        if self.path=='/health':return self.respond(200,dict(status='ok',collection_mode='summaries' if os.environ.get('TELEMETRY_SUMMARIES_ONLY')=='1' else 'full'))
        if self.path=='/api/v1/dashboard':
            if not self.authenticate('admin'):return self.respond(401,dict(error='Admin credential required'))
            return self.respond(200,dashboard(self.server.database))
        if self.path=='/api/v1/package':
            if not self.authenticate('admin'):return self.respond(401,dict(error='Admin credential required'))
            package=Path(os.environ.get('TELEMETRY_PACKAGE_PATH','/var/lib/civcollector/packages/CivAutoPlayer-Windows.zip'))
            if not package.is_file():return self.respond(404,dict(error='Package not published yet'))
            self.send_response(200)
            self.send_header('Content-Type','application/zip')
            self.send_header('Content-Disposition','attachment; filename="CivAutoPlayer-Windows.zip"')
            self.send_header('Content-Length',str(package.stat().st_size))
            self.send_header('Cache-Control','no-store')
            self.end_headers()
            try:
                with package.open('rb') as stream:shutil.copyfileobj(stream,self.wfile,64*1024)
            except (BrokenPipeError,ConnectionResetError):pass
            return
        self.respond(404,dict(error='Not found'))

    def do_POST(self):
        if self.path=='/api/v1/remote-worker':
            if not self.authenticate('admin'):return self.respond(401,dict(error='Admin credential required'))
            try:
                length=int(self.headers.get('Content-Length','0'))
                if not 0<length<=128 or self.headers.get('Transfer-Encoding'):raise ValueError()
                body=json.loads(self.rfile.read(length))
                if set(body)!={'enabled'} or type(body['enabled']) is not bool:raise ValueError()
            except (ValueError,TypeError):return self.respond(400,dict(error='Expected enabled boolean'))
            return self.remote_control('on' if body['enabled'] else 'off')
        enrollment_request=self.path=='/api/v1/enrollment'
        redeem_request=self.path=='/api/v1/enroll'
        worker=self.authenticate('admin' if enrollment_request else 'worker')
        if not worker and not redeem_request:return self.respond(401,dict(error='Credential required'))
        if self.path not in ('/api/v1/ingest','/api/v1/summary','/api/v1/heartbeat','/api/v1/enrollment','/api/v1/enroll'):
            return self.respond(404,dict(error='Not found'))
        try:
            if self.path.endswith(('ingest','summary')):
                database=Path(self.server.database)
                storage=sum(p.stat().st_size for p in (database,Path(str(database)+'-wal')) if p.exists())
                limit=int(os.environ.get('TELEMETRY_MAX_DATABASE_MB','1024'))*1024*1024
                if storage>limit or shutil.disk_usage(database.parent).free<512*1024*1024:
                    return self.respond(507,dict(error='Storage limit reached; retain local records'))
            if self.headers.get('Transfer-Encoding'):raise ValueError('Chunked requests not accepted')
            length=int(self.headers.get('Content-Length','0'))
            if length<=0 or length>MAX_BODY:return self.respond(413,dict(error='Body must be 1 byte to 2 MiB'))
            coding=self.headers.get('Content-Encoding','identity').lower()
            if coding not in ('identity','gzip'):
                return self.respond(415,dict(error='Unsupported content encoding'))
            data=self.rfile.read(length)
            if coding=='gzip':
                try:
                    with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
                        data=stream.read(MAX_BODY+1)
                except (OSError,EOFError,zlib.error):
                    return self.respond(400,dict(error='Invalid gzip body'))
                if len(data)>MAX_BODY:return self.respond(413,dict(error='Decoded body exceeds 2 MiB'))
            body=json.loads(data)
            if enrollment_request:
                if not isinstance(body,dict):raise ValueError('Expected object')
                return self.respond(200,enrollment(self.server.database,body.get('worker_id')))
            if redeem_request:
                return self.respond(200,redeem(self.server.database,self.headers.get('Authorization','').removeprefix('Bearer ')))
            if self.path.endswith('heartbeat'):
                if not isinstance(body,dict) or len(encoded(body))>32768:raise ValueError('Invalid heartbeat')
                with connect(self.server.database) as db:
                    db.execute('UPDATE workers SET last_seen=?,heartbeat=? WHERE id=?',(time.time(),encoded(body),worker))
                return self.respond(200,dict(accepted=True))
            if self.path.endswith('/summary'):
                if len(encoded(body))>65536:raise ValueError('Summary exceeds limit')
                return self.respond(200,ingest_summary(self.server.database,worker,body))
            if os.environ.get('TELEMETRY_SUMMARIES_ONLY')=='1':
                _,_,rows,_=validate(body)
                slim=dict(body,events=[],progress=rows[-1] if rows else {})
                evidence=next((r.get('state_sha256') for r in rows if r['type']=='comparison_start_verified'),None)
                if evidence is not None:slim['comparison_state_sha256']=evidence
                if not rows:
                    with connect(self.server.database) as db:
                        last=db.execute('SELECT payload FROM events WHERE worker=? AND run=? AND sequence>=0 ORDER BY sequence DESC LIMIT 1',(worker,body['run_id'])).fetchone()
                    if last:slim['progress']=json.loads(event_json(last[0]))
                return self.respond(200,ingest_summary(self.server.database,worker,slim))
            self.respond(200,ingest(self.server.database,worker,body))
        except (ValueError,TypeError,RecursionError,UnicodeError):
            self.respond(400,dict(error='Invalid or conflicting upload; check IDs, sequences and schema'))
        except sqlite3.Error:
            self.respond(503,dict(error='Storage unavailable; retry later'))

    def setup(self):
        super().setup();self.connection.settimeout(20)

    def remote_control(self,command):
        try:
            with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as client:
                client.settimeout(25);client.connect('/run/civ-wine-control/control.sock')
                client.sendall((json.dumps(dict(command=command))+'\n').encode())
                response=client.makefile('rb').readline(262144)
            value=json.loads(response)
            self.respond(503 if 'error' in value else 200,value)
        except (OSError,ValueError):self.respond(503,dict(error='Remote worker control unavailable'))


def serve(database,host='127.0.0.1',port=8765):
    server=ThreadingHTTPServer((host,port),Handler);server.database=str(database)
    return server


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--database',type=Path,default=Path('telemetry/collector.sqlite'))
    sub=ap.add_subparsers(dest='command',required=True)
    run=sub.add_parser('serve');run.add_argument('--port',type=int,default=8765)
    add=sub.add_parser('add-worker');add.add_argument('worker');add.add_argument('--credential',type=Path,required=True)
    add.add_argument('--admin',action='store_true')
    revoke=sub.add_parser('revoke');revoke.add_argument('worker')
    args=ap.parse_args();initialize(args.database)
    if args.command=='add-worker':
        provision(args.database,args.worker,'admin' if args.admin else 'worker',args.credential)
        print(f'Credential saved to {args.credential}; keep it private.')
    elif args.command=='revoke':
        with connect(args.database) as db:db.execute('UPDATE workers SET revoked=1 WHERE id=?',(args.worker,))
    else:
        server=serve(args.database,port=args.port)
        print(f'Collector listening on http://127.0.0.1:{args.port}',flush=True)
        try:server.serve_forever()
        except KeyboardInterrupt:pass
        finally:server.server_close()


if __name__=='__main__':main()
