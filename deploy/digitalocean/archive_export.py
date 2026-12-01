"""Private SSH-only export of finalized server episodes; no game binaries or credentials."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re
import tarfile
import io
import sqlite3

ROOT=Path('/var/lib/civwine/sessions')
EXPORT=Path('/var/lib/civwine/archive-exports')
ID=re.compile(r'^[A-Za-z0-9_-]{1,96}$')


def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
    return h.hexdigest()


def summary_received(run,folder):
    worker=json.loads(Path('/var/lib/civwine/worker-credential.json').read_text())['worker_id']
    db=sqlite3.connect('file:/var/lib/civcollector/collector.sqlite?mode=ro',uri=True)
    try:row=db.execute('SELECT summary FROM runs WHERE worker=? AND id=?',(worker,run)).fetchone()
    finally:db.close()
    return bool(row and row[0] and json.loads(row[0])==json.loads((folder/'summary.json').read_text()))


def episodes():
    for meta in ROOT.rglob('metadata.json'):
        folder=meta.parent
        if (folder/'summary.json').is_file() and not (folder/'local-archive-receipt.json').exists():
            yield folder


def pack(run):
    if not ID.fullmatch(run):raise ValueError('Invalid run')
    matches=[p for p in episodes() if p.name==run]
    if len(matches)!=1:raise ValueError('Require one finalized unarchived episode')
    folder=matches[0].resolve()
    if not folder.is_relative_to(ROOT.resolve()) or folder.is_symlink():raise ValueError('Unexpected episode path')
    EXPORT.mkdir(mode=0o700,exist_ok=True)
    target=EXPORT/(run+'.tar.gz');manifest={}
    files={p.relative_to(folder).as_posix():p for p in folder.rglob('*')
           if p.is_file() and not p.is_symlink() and p.suffix.lower() in ('.json','.jsonl','.png','.log','.txt')
           and 'credential' not in p.name.lower()}
    for name in ('bot.log','bot-error.log','dosbox.log','result.json','status.json'):
        path=folder.parent.parent/name
        if path.is_file() and not path.is_symlink():files['attempt/'+name]=path
    for name,p in files.items():manifest[name]=dict(sha256=digest(p),bytes=p.stat().st_size)
    temporary=target.with_suffix('.tmp')
    with tarfile.open(temporary,'w:gz',compresslevel=3) as archive:
        for name,p in sorted(files.items()):archive.add(p,arcname=name,recursive=False)
        content=json.dumps(dict(run_id=run,files=manifest),sort_keys=True).encode()
        info=tarfile.TarInfo('archive-manifest.json');info.size=len(content);info.mode=0o600
        archive.addfile(info,io.BytesIO(content))
    temporary.chmod(0o600);temporary.replace(target)
    return dict(run_id=run,path=str(target),sha256=digest(target),bytes=target.stat().st_size)


def acknowledge(run,expected):
    target=EXPORT/(run+'.tar.gz')
    if not ID.fullmatch(run) or not re.fullmatch(r'[a-f0-9]{64}',expected):raise ValueError('Invalid receipt')
    if digest(target)!=expected:raise ValueError('Archive checksum changed')
    folder=next(p for p in episodes() if p.name==run).resolve()
    if not summary_received(run,folder):
        return dict(acknowledged=False,run_id=run,raw_bytes_archived=0,pending_summary=True)
    with tarfile.open(target,'r:gz') as archive:
        manifest=json.load(archive.extractfile('archive-manifest.json'))
    # Prune only copied heavy files of a finalized episode. Keep metadata,
    # summaries and outer status/results for the worker's own progress display.
    remove=[]
    for name,record in manifest['files'].items():
        if name in ('metadata.json','summary.json') or name.startswith('attempt/'):continue
        path=(folder/name).resolve()
        if not path.is_relative_to(folder):raise ValueError('Unexpected archive member')
        if path.exists():
            if digest(path)!=record['sha256']:raise ValueError('Recording changed after export')
            remove.append(path)
    removed=sum(p.stat().st_size for p in remove)
    for path in remove:path.unlink()
    (folder/'local-archive-receipt.json').write_text(json.dumps(dict(run_id=run,sha256=expected,raw_bytes_archived=removed)))
    target.unlink()
    return dict(acknowledged=True,run_id=run,raw_bytes_archived=removed)


def main():
    ap=argparse.ArgumentParser();ap.add_argument('action',choices=('list','pack','ack'))
    ap.add_argument('run',nargs='?');ap.add_argument('sha256',nargs='?');a=ap.parse_args()
    result=([p.name for p in episodes()] if a.action=='list' else pack(a.run) if a.action=='pack' else acknowledge(a.run,a.sha256))
    print(json.dumps(result),flush=True)


if __name__=='__main__':main()
