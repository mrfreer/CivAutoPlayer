"""Run a fixed saved-position experiment inside the existing Wine worker unit."""
import json
from pathlib import Path
import signal
import subprocess
import time
from telemetry_uploader import sync

BASE=Path('/var/lib/civwine')
def save(path,value):
    temp=path.with_suffix('.tmp');temp.write_text(json.dumps(value));temp.replace(path)

def pending():
    request=BASE/'comparison-request.json'
    if not request.exists():return None
    name=json.loads(request.read_text())['directory']
    if Path(name).name!=name or name in ('.','..'):raise ValueError('Invalid experiment directory')
    root=BASE/'comparisons'/name
    return root if not (root/'SESSION_FINISHED').exists() else None

def run(root):
    token=json.loads((BASE/'worker-credential.json').read_text())['token']
    state_path=BASE/'paired-upload.json';state=json.loads(state_path.read_text()) if state_path.exists() else {}
    stopped=False
    def stop(*_):
        nonlocal stopped
        stopped=True
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    process=subprocess.Popen(['wine','cmd','/c','Z:\\var\\lib\\civwine\\paired-run.cmd'])
    next_upload=0;stopping=None;started=time.time()
    def update():
        try:upload=sync([root],'https://167.99.233.125',token,state)
        except Exception as exc:upload=dict(error=type(exc).__name__)
        save(state_path,state)
        report=json.loads((root/'comparison-report.json').read_text()) if (root/'comparison-report.json').exists() else {}
        batch=json.loads((root/'batch.json').read_text()) if (root/'batch.json').exists() else {}
        save(BASE/'report.json',dict(mode='paired_comparison',last_update=time.time(),upload=upload,
            experiment=root.name,current_job=batch.get('active_attempt'),comparison=report,
            finished_games=sum(1 for p in root.rglob('summary.json'))))
    while process.poll() is None:
        now=time.time()
        if stopped or (BASE/'STOP').exists() or now-started>7200:
            (root/'STOP').touch()
            if stopping is None:stopping=now
        if now>=next_upload:update();next_upload=time.time()+30
        if stopping and now-stopping>90:
            subprocess.run(['wineserver','-k'],timeout=15);process.wait(timeout=20)
        time.sleep(1)
    update()
    save(root/'SESSION_FINISHED',dict(exit_code=process.returncode,finished_at=time.time()))

if __name__=='__main__':
    root=pending()
    if root:run(root)
