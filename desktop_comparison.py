"""Run one desktop paired comparison with live uploads and an owned STOP file."""
import argparse
import json
from pathlib import Path
import signal
import subprocess
import sys
import time
from telemetry_uploader import sync
from batch import set_awake

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('output','bot','dosbox','base-config','game-dir','credential','glyph-template'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--url',default='https://167.99.233.125')
    parser.add_argument('--max-seconds',type=int,default=900)
    args=parser.parse_args();root=args.output.resolve()
    token=json.loads(args.credential.read_text())['token']
    state={};checkpoint=root/'upload-state.json'
    if checkpoint.exists():state=json.loads(checkpoint.read_text())
    def stop(*_):(root/'STOP').touch()
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    command=[sys.executable,str(Path(__file__).with_name('paired_comparison.py')),'run','--background-window','--max-seconds',str(args.max_seconds)]
    for name in ('output','bot','dosbox','base_config','game_dir','glyph_template'):
        command+=['--'+name.replace('_','-'),str(getattr(args,name).resolve())]
    def upload():
        try:result=sync([root],args.url,token,state)
        except Exception as exc:result=dict(error=type(exc).__name__)
        temporary=checkpoint.with_suffix('.tmp');temporary.write_text(json.dumps(state));temporary.replace(checkpoint)
        print(json.dumps(result),flush=True)
    set_awake(True)
    try:
        with (root/'runner.log').open('w') as log:
            child=subprocess.Popen(command,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
            while child.poll() is None:
                upload()
                for _ in range(30):
                    if child.poll() is not None:break
                    time.sleep(1)
            upload()
            (root/'desktop-session.json').write_text(json.dumps(dict(exit_code=child.returncode,finished_at=time.time())))
    finally:set_awake(False)

if __name__=='__main__':main()
