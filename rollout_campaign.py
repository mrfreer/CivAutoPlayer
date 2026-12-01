"""Replace supervisors after a recorded game boundary, preserving each deadline."""
import json
import msvcrt
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parent


def read(path):
    try:return json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError,ValueError):return None


def released(path):
    try:
        with path.open('r+b') as f:
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
        return True
    except OSError:return False


def main():
    source=Path(sys.argv[1]).resolve();bot=Path(sys.argv[2]).resolve()
    if source.parent != ROOT/'batches' or not bot.is_file():raise ValueError('Invalid rollout paths')
    dest=ROOT/'batches'/time.strftime('parallel-test-%Y%m%d-%H%M%S')
    dest.mkdir()
    workers={}
    for old in source.glob('worker-*'):
        state=read(old/'trials/batch.json')
        if not state or (old/'trials/STOP').exists():continue
        workers[old.name]=dict(count=len(state['attempts']),
            deadline=state['started_at']+state['limits']['max_hours']*3600,phase='waiting')
        (dest/old.name/'trials').mkdir(parents=True)
    def save():
        temp=dest/'rollout.tmp'
        temp.write_text(json.dumps(dict(source=str(source),bot=str(bot),workers=workers),indent=2))
        temp.replace(dest/'rollout.json')
    save()
    while any(w['phase'] in ('waiting','stopping') for w in workers.values()):
        for name,w in workers.items():
            if w['phase'] not in ('waiting','stopping'):continue
            old=source/name;new=dest/name;stop=old/'trials/STOP'
            if (dest/'STOP').exists() or (new/'trials/STOP').exists():
                w['phase']='cancelled';continue
            if time.time()>=w['deadline']:
                w['phase']='deadline';continue
            state=read(old/'trials/batch.json')
            if not state:continue
            if w['phase']=='waiting':
                if stop.exists():w['phase']='cancelled';continue
                if len(state['attempts'])<=w['count']:continue
                stop.touch();w['phase']='stopping';save()
            if not released(old/'trials/supervisor.lock'):continue
            remaining=(w['deadline']-time.time())/3600
            if remaining<=0:w['phase']='deadline';continue
            # Reuse the private game copy only after the old supervisor released it.
            args=[sys.executable,str(ROOT/'batch.py'),'--output',str(new/'trials'),
                '--base-config',str(old/'low-load-base.conf'),'--game-dir',str(old/'game-source'),
                '--bot',str(bot),'--background-window','--games','1000','--max-attempts','1000',
                '--turns','0','--continue-on-failure','--failure-cooldown','60',
                '--max-seconds','43200','--stall-seconds','600','--max-hours',str(remaining),
                '--keep-awake','--seed',state['settings']['seed']]
            with (new/'supervisor.log').open('w') as out,(new/'supervisor-error.log').open('w') as err:
                proc=subprocess.Popen(args,cwd=ROOT,stdout=out,stderr=err,
                                      creationflags=subprocess.CREATE_NO_WINDOW)
            w.update(phase='launched',pid=proc.pid,launched_at=time.time())
            save()
        save();time.sleep(1)


if __name__=='__main__':main()
