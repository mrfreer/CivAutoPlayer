"""One foreground Wine worker, continuous sessions, live upload, graceful stop."""
import json, os, signal, subprocess, time, uuid
from pathlib import Path
from telemetry_uploader import sync

BASE=Path('/var/lib/civwine')
def save(path,value):
    temp=path.with_suffix('.tmp');temp.write_text(json.dumps(value));temp.replace(path)

def main():
    import paired_session
    comparison=paired_session.pending()
    if comparison:
        paired_session.run(comparison)
        return
    config=dict(session=time.strftime('%Y%m%dT%H%M%SZ',time.gmtime())+'_'+uuid.uuid4().hex[:8])
    root=BASE/'sessions'/config['session'];root.mkdir(parents=True,exist_ok=True)
    token=json.loads((BASE/'worker-credential.json').read_text())['token']
    state_path=BASE/'live-upload.json'
    state=json.loads(state_path.read_text()) if state_path.exists() else {}
    requested_stop=False
    def stop(*_):
        nonlocal requested_stop
        requested_stop=True
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    def win(path):return 'Z:'+str(path).replace('/','\\')
    game=BASE/'CivAutoPlayer'
    command=(f'@echo off\r\ncd /d {win(game)}\r\n'
        f'"Civ Worker.exe" --internal-batch --output {win(root)} '
        f'--base-config {win(game/"dosbox-base.conf")} --game-dir {win(game/"game")} '
        f'--bot "{win(game/"Civ Auto Player.exe")}" --dosbox {win(game/"dosbox/DOSBox.exe")} '
        f'--games 1000 --max-attempts 1000 --turns 0 --max-seconds 43200 --max-hours 24 '
        f'--stall-seconds 600 --bot-profile balanced --split eval --continue-on-failure --failure-cooldown 60 '
        f'< NUL > {win(root/"worker.log")} 2>&1\r\n')
    cmd=BASE/'live.cmd';cmd.write_bytes(command.encode())
    process=subprocess.Popen(['wine','cmd','/c',win(cmd)])
    next_upload=0;stopping=None;last={}
    while True:
        now=time.time()
        if requested_stop or (BASE/'STOP').exists():
            (root/'STOP').touch()
            if stopping is None:stopping=now
        if now>=next_upload or process.poll() is not None:
            try:last=sync([BASE/'sessions'],'https://167.99.233.125',token,state)
            except Exception as exc:last=dict(error=type(exc).__name__)
            save(state_path,state)
            summaries=[]
            progress={}
            for path in root.glob('attempt-*/status.json'):
                try:progress=json.loads(path.read_text())
                except (ValueError,OSError):pass
            for path in root.rglob('summary.json'):
                try:summaries.append(json.loads(path.read_text()))
                except (ValueError,OSError):pass
            save(BASE/'report.json',dict(session=config['session'],last_update=now,upload=last,
                progress=progress,finished_games=len(summaries),summaries=summaries[-20:],output=str(root)))
            next_upload=now+30
        if process.poll() is not None:break
        if stopping and now-stopping>90:
            subprocess.run(['wineserver','-k'],timeout=15);process.wait(timeout=20)
        time.sleep(1)
    try:last=sync([BASE/'sessions'],'https://167.99.233.125',token,state);save(state_path,state)
    except Exception:pass

if __name__=='__main__':main()
