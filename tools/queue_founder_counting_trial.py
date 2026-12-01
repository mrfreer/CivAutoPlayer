"""Wait for the declared desktop memory reserve, then run one frozen trial."""
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import batch
import paired_comparison as paired
from launch_attacking_12hour import free_commit


def main():
    receipt=ROOT/'build/founder-counting-queue.json'
    stop=ROOT/'build/founder-counting-queue.STOP'
    previous=paired.read(receipt) if receipt.exists() else None
    if (ROOT/'build/founder-counting-trial-latest.json').exists() or (previous and not (
            previous.get('phase')=='needs_attention' and previous.get('exit_code') not in (None,0))):
        raise RuntimeError('Queue/trial already registered; do not duplicate it')
    binary=ROOT/'dist-founder-counting/Civ Auto Player.exe'
    frozen={str(p):paired.digest(p) for p in list(ROOT.glob('*.py'))+[
        binary,ROOT/'tools/run_founder_counting_trial.py',ROOT/'tools/gameplay_scorecard.py',
        ROOT/'build/founder-counting-full-tests.log']}
    status=dict(phase='waiting_for_memory',pid=os.getpid(),started=datetime.now(timezone.utc).isoformat(),
        required_commit_gib=2.5,maximum_wait_hours=6,games_started=0,
        frozen_sha256=frozen,stop_file=str(stop),local_only=True)
    if previous:
        status['previous_prelaunch_attempt']=previous
        error=ROOT/'build/founder-counting-trial-error.log'
        if error.exists():status['previous_prelaunch_error']=error.read_text()
    def persist():paired.write(receipt,status)
    persist();deadline=time.monotonic()+6*3600
    try:
        batch.set_awake(True)
        while True:
            if stop.exists():status['phase']='cancelled';persist();return
            reserve=free_commit();status['available_commit_gib']=round(reserve/2**30,2);persist()
            # Leave startup headroom so the child does not consume the reserve
            # that made it eligible; still recheck the trial's own 2 GiB guard.
            if reserve>=2.5*1024**3:break
            if time.monotonic()>=deadline:status['phase']='memory_wait_expired';persist();return
            time.sleep(10)
        if any(paired.digest(Path(p))!=sha for p,sha in frozen.items()):
            raise RuntimeError('Trial inputs changed while queued; revalidate before launch')
        status.update(phase='launching',launch_time=datetime.now(timezone.utc).isoformat());persist()
        with (ROOT/'build/founder-counting-trial.log').open('w') as stdout, \
                (ROOT/'build/founder-counting-trial-error.log').open('w') as stderr:
            child=subprocess.Popen([sys.executable,str(ROOT/'tools/run_founder_counting_trial.py')],
                cwd=ROOT,stdout=stdout,stderr=stderr,creationflags=subprocess.CREATE_NO_WINDOW)
            status.update(child_pid=child.pid,phase='trial_running');persist()
            while child.poll() is None:
                if stop.exists():
                    latest=ROOT/'build/founder-counting-trial-latest.json'
                    if latest.exists():(Path(paired.read(latest)['output'])/'STOP').touch()
                time.sleep(2)
        status.update(phase='trial_finished' if child.returncode==0 else 'needs_attention',
                      exit_code=child.returncode,finished=datetime.now(timezone.utc).isoformat());persist()
    except BaseException as exc:
        status.update(phase='needs_attention',error=repr(exc));persist();raise
    finally:batch.set_awake(False)


if __name__=='__main__':main()
