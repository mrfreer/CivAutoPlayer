"""Fixed local Unix socket controller; no user supplied commands or paths."""
import json, os, grp, socketserver, subprocess, time
from pathlib import Path

BASE=Path('/var/lib/civwine')
UNIT='civ-wine-worker.service'
SOCKET='/run/civ-wine-control/control.sock'

def read_json(path):
    # Wine owns this directory: never follow a worker-created symlink as root.
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW)) as stream:
        return json.loads(stream.read(262144))

def touch_stop():
    descriptor=os.open(BASE/'STOP',os.O_WRONLY|os.O_CREAT|os.O_NOFOLLOW,0o644)
    os.close(descriptor)

def active():
    return subprocess.run(['systemctl','is-active','--quiet',UNIT]).returncode==0

def status():
    config=read_json(BASE/'session.json') if (BASE/'session.json').exists() else {}
    report=BASE/'report.json'
    details=read_json(report) if report.exists() else {}
    running=active()
    return dict(running=running,phase=('stopping' if (BASE/'STOP').exists() else 'running') if running else 'off',
                started_at=config.get('started_at'),deadline=None,enabled=not (BASE/'STOP').exists(),profile='balanced',details=details)

def action(command):
    if command=='status':return status()
    if command=='off':
        touch_stop()
        return status()
    if command!='on':raise ValueError('Unknown command')
    if active():return status()
    now=time.time()
    config=dict(started_at=now,deadline=None,session=time.strftime('%Y%m%dT%H%M%SZ',time.gmtime(now)))
    for path in (BASE/'STOP',BASE/'report.json'):
        path.unlink(missing_ok=True)
    path=BASE/'session.json'
    descriptor=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_TRUNC|os.O_NOFOLLOW,0o644)
    with os.fdopen(descriptor,'w') as stream:json.dump(config,stream)
    os.chmod(path,0o644,follow_symlinks=False)
    subprocess.run(['systemctl','start',UNIT],check=True,timeout=20)
    return status()

class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(5)
        try:
            request=json.loads(self.rfile.readline(128))
            if set(request)!={'command'}:raise ValueError()
            result=action(request['command'])
        except Exception:result=dict(error='Worker control unavailable')
        self.wfile.write((json.dumps(result)+'\n').encode())

if __name__=='__main__':
    Path(SOCKET).unlink(missing_ok=True)
    with socketserver.UnixStreamServer(SOCKET,Handler) as server:
        os.chown(SOCKET,0,grp.getgrnam('civcollector').gr_gid);os.chmod(SOCKET,0o660)
        server.serve_forever()
