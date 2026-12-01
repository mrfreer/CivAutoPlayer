"""Pull finalized server game recordings into the desktop archive over SSH."""
import argparse
import hashlib
import json
import re
from pathlib import Path
import subprocess
import tarfile
import time

BASE=Path(__file__).resolve().parent
DEFAULT=BASE/'telemetry/server-archive'
REMOTE='root@167.99.233.125'
KEY=Path.home()/'.ssh/id_ed25519'


def remote(*args):
    if any(not re.fullmatch(r'[A-Za-z0-9_-]+',str(a)) for a in args):raise ValueError('Invalid export argument')
    command=['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=20','-i',str(KEY),REMOTE,
             'python3 /opt/civ-wine/archive_export.py '+' '.join(args)]
    result=subprocess.run(command,check=True,capture_output=True,timeout=180)
    return json.loads(result.stdout)


def verify_extract(archive,destination,expected):
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=expected:raise ValueError('Download checksum mismatch')
    destination.mkdir(parents=True,exist_ok=True)
    with tarfile.open(archive,'r:gz') as packed:
        members=packed.getmembers()
        if len({m.name for m in members})!=len(members):raise ValueError('Duplicate archive member')
        for m in members:
            path=(destination/m.name).resolve()
            if not m.isfile() or not path.is_relative_to(destination.resolve()):raise ValueError('Unsafe archive member')
        manifest=json.load(packed.extractfile('archive-manifest.json'))
        if {m.name for m in members}!={'archive-manifest.json',*manifest['files']}:
            raise ValueError('Archive file list differs from manifest')
        # Verify all content before extracting or acknowledging any server data.
        for name,record in manifest['files'].items():
            data=packed.extractfile(name).read()
            if len(data)!=record['bytes'] or hashlib.sha256(data).hexdigest()!=record['sha256']:
                raise ValueError('Archived member checksum mismatch')
        packed.extractall(destination,filter='data')
    for name,record in manifest['files'].items():
        if hashlib.sha256((destination/name).read_bytes()).hexdigest()!=record['sha256']:
            raise ValueError('Extracted file checksum mismatch')
    return manifest


def sync(root=DEFAULT):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    archived=0;raw_bytes=0
    for run in remote('list'):
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,96}',run):raise ValueError('Invalid run')
        info=remote('pack',run)
        if info['path']!='/var/lib/civwine/archive-exports/'+run+'.tar.gz':raise ValueError('Unexpected export path')
        package=root/'packages'/(run+'.tar.gz');package.parent.mkdir(exist_ok=True)
        temp=package.with_suffix('.part')
        subprocess.run(['scp','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=20',
                        '-i',str(KEY),REMOTE+':'+info['path'],str(temp)],check=True,capture_output=True,timeout=180)
        verify_extract(temp,root/'episodes'/run,info['sha256']);temp.replace(package)
        result=remote('ack',run,info['sha256'])
        (root/'episodes'/run/'download-receipt.json').write_text(json.dumps(dict(archive=info,server=result),indent=2))
        archived+=1;raw_bytes+=result['raw_bytes_archived']
        print(json.dumps(dict(archived_run=run,raw_bytes=raw_bytes)),flush=True)
    return dict(downloaded_games=archived,raw_bytes=raw_bytes)


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--watch',action='store_true')
    ap.add_argument('--interval',type=int,default=300);ap.add_argument('--root',type=Path,default=DEFAULT)
    a=ap.parse_args()
    if a.interval<60:ap.error('Interval must be at least 60 seconds')
    request=a.root/'sync-request.json'
    while True:
        request.unlink(missing_ok=True)
        try:print(json.dumps(sync(a.root)),flush=True)
        except Exception as exc:print(json.dumps(dict(error=type(exc).__name__,recordings_retained=True)),flush=True)
        if not a.watch:break
        for _ in range(a.interval):
            if request.exists():break
            time.sleep(1)


if __name__=='__main__':main()
