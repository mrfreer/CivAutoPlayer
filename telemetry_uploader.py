"""Resumable game-record uploader; original episode files remain the durable queue."""
import argparse
import gzip
import json
from pathlib import Path
import time
from urllib.parse import urlparse
from urllib.request import Request, urlopen


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def endpoint(url):
    parsed=urlparse(url)
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError('Use a server URL without credentials, queries or fragments')
    if parsed.scheme!='https' and not (parsed.scheme=='http' and parsed.hostname in ('127.0.0.1','localhost','::1')):
        raise ValueError('Remote uploads require HTTPS')
    return url.rstrip('/')


def post(url,token,body):
    # Do not forward bearer credentials through an HTTP redirect.
    from urllib.request import HTTPRedirectHandler, build_opener
    class RejectRedirect(HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):return None
    payload=json.dumps(body,allow_nan=False,separators=(',',':')).encode()
    headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'}
    if url.endswith('/api/v1/ingest') and len(payload)>=4096:
        packed=gzip.compress(payload,compresslevel=3,mtime=0)
        if len(packed)<len(payload):
            payload=packed;headers['Content-Encoding']='gzip'
    req=Request(url,data=payload,headers=headers)
    with build_opener(RejectRedirect).open(req,timeout=25) as response:
        return json.load(response)


def upload_episode(folder,url,token,checkpoint):
    meta=read(folder/'metadata.json');run=meta['run_id']
    events=folder/'events.jsonl'
    if checkpoint.get('finished'):return 0
    offset=checkpoint.get('offset',0);sent=0
    if offset>events.stat().st_size:raise ValueError('Episode event file shrank')
    with events.open('rb') as stream:
        stream.seek(offset)
        while True:
            rows=[];size=0
            for _ in range(128):
                before=stream.tell();line=stream.readline()
                if not line:break
                if not line.endswith(b'\n'):
                    stream.seek(before);break  # writer has not finished the last record
                if rows and size+len(line)>1000000:
                    stream.seek(before);break
                if len(line)>1500000:raise ValueError('Event exceeds upload limit')
                rows.append(json.loads(line));size+=len(line)
            position=stream.tell()
            at_end=not stream.read(1);stream.seek(position)
            summary=read(folder/'summary.json') if at_end and (folder/'summary.json').exists() else None
            if not rows and summary is None:break
            response=post(url+'/api/v1/ingest',token,
                          dict(run_id=run,metadata=meta,events=rows,summary=summary))
            if response.get('accepted') is not True:raise ValueError('Upload not acknowledged')
            checkpoint.update(offset=position,finished=summary is not None)
            sent+=len(rows)
            if summary is not None or at_end:break
    return sent


def upload_summary(folder,url,token,checkpoint):
    if checkpoint.get('summary_finished'):return 0
    meta=read(folder/'metadata.json');last=None;evidence=None
    with (folder/'events.jsonl').open('rb') as stream:
        for line in stream:
            if not line.endswith(b'\n'):break
            event=json.loads(line);last=event
            if event['type']=='comparison_start_verified':evidence=event.get('state_sha256')
    if last is None:return 0
    summary=read(folder/'summary.json') if last['type']=='run_finished' and (folder/'summary.json').exists() else None
    if checkpoint.get('summary_sequence')==last['sequence'] and summary is None:return 0
    body=dict(run_id=meta['run_id'],metadata=meta,summary=summary,
              progress={k:last[k] for k in ('sequence','type','turn') if k in last})
    if evidence is not None:body['comparison_state_sha256']=evidence
    response=post(url+'/api/v1/summary',token,body)
    if response.get('accepted') is not True:raise ValueError('Summary not acknowledged')
    checkpoint.update(summary_sequence=last['sequence'],summary_finished=summary is not None)
    return 1


def sync(roots,url,token,state,mode='auto'):
    uploaded=0;failures=[];workers=[];storage_blocked=False
    if mode=='auto':
        try:
            with urlopen(url+'/health',timeout=15) as response:mode=json.load(response).get('collection_mode','full')
        except Exception:mode='summaries' if url.startswith('https://') else 'full'
    for root in roots:
        for batch in root.rglob('batch.json'):
            try:
                b=read(batch)
                workers.append(dict(worker=batch.parent.parent.name,batch=root.name,
                    profile=b.get('settings',{}).get('bot_profile','standard'),phase=b.get('phase'),
                    active_attempt=b.get('active_attempt'),finished_attempts=len(b.get('attempts',[]))))
            except (OSError,ValueError):pass
        for meta in root.rglob('metadata.json'):
            folder=meta.parent
            if any((p/'TELEMETRY_LOCAL_ONLY').exists() for p in (folder,*folder.parents)):continue
            if not (folder/'events.jsonl').is_file():continue
            key=str(folder.resolve())
            checkpoint=state.setdefault(key,{})
            try:uploaded+=(upload_summary if mode=='summaries' else upload_episode)(folder,url,token,checkpoint)
            except Exception as exc:
                # Never log the credential, event contents, or URL query parameters.
                failure=dict(run=folder.name,error=type(exc).__name__)
                if isinstance(getattr(exc,'code',None),int):failure['status']=exc.code
                failures.append(failure)
                if failure.get('status')==507:
                    # The whole collector is full. Keep all remaining records
                    # queued instead of hammering it once for every episode.
                    storage_blocked=True
                    break
        if storage_blocked:break
    post(url+'/api/v1/heartbeat',token,dict(workers=workers[:100],pending_errors=failures[:50]))
    return dict(uploaded_events=uploaded,errors=failures)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--url',default='http://127.0.0.1:8765')
    ap.add_argument('--credential',type=Path,required=True)
    ap.add_argument('--root',type=Path,action='append',required=True)
    ap.add_argument('--state',type=Path,default=Path('telemetry/upload-state.json'))
    ap.add_argument('--watch',action='store_true');ap.add_argument('--interval',type=int,default=60)
    ap.add_argument('--stop-file',type=Path)
    ap.add_argument('--mode',choices=('auto','full','summaries'),default='auto')
    args=ap.parse_args();url=endpoint(args.url)
    if args.interval<10:ap.error('Interval must be at least ten seconds')
    if any(not root.is_dir() for root in args.root):ap.error('Every recording root must exist')
    credential=read(args.credential)
    if credential.get('role')!='worker':ap.error('Use a worker credential')
    state=read(args.state) if args.state.exists() else {}
    args.state.parent.mkdir(parents=True,exist_ok=True)
    while True:
        try:
            result=sync(args.root,url,credential['token'],state,args.mode)
            print(json.dumps(result),flush=True)
        except Exception as exc:
            print(json.dumps(dict(error=type(exc).__name__,retry='Original recordings retained')),flush=True)
        finally:
            temp=args.state.with_suffix('.tmp');temp.write_text(json.dumps(state),encoding='utf-8');temp.replace(args.state)
        if not args.watch:break
        for _ in range(args.interval):
            if args.stop_file and args.stop_file.exists():return
            time.sleep(1)


if __name__=='__main__':main()
