"""Wait for a specific fresh-start batch, then launch the authorized tournament."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import batch
import paired_comparison as paired
from launch_attacking_12hour import free_commit
from tools.run_profile_tournament import launch, PROFILES


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--starts-folder',type=Path,required=True)
    args=parser.parse_args()
    receipt=ROOT/'build/profile-tournament-30-queue.json'
    stop=ROOT/'build/profile-tournament-30-queue.STOP'
    state=dict(phase='preparing_maps',starts_folder=str(args.starts_folder),maps=30,
               games=30*len(PROFILES),hours=60,stop_file=str(stop),started=datetime.now(timezone.utc).isoformat())
    def persist():
        state['updated']=datetime.now(timezone.utc).isoformat()
        paired.write(receipt,state)
    deadline=time.monotonic()+7200
    batch.set_awake(True)
    try:
        while True:
            if stop.exists():
                state['phase']='cancelled';persist();return
            if time.monotonic()>deadline:
                raise RuntimeError('Preparation/resource wait exceeded two hours; no games launched')
            manifest=paired.read(args.starts_folder/'starts.json') if (args.starts_folder/'starts.json').exists() else {}
            state['prepared_maps']=len(manifest.get('starts',[]))
            latest=paired.read(ROOT/'build/pre-founding-starts-latest.json')
            ready=(Path(latest['output']).resolve()==args.starts_folder.resolve()
                   and len(latest.get('starts',[]))==30)
            state['free_commit_gib']=round(free_commit()/2**30,2)
            if ready:
                state['phase']='waiting_for_resources'
                if free_commit()>=3*1024**3 and shutil.disk_usage(ROOT).free>=4*1024**3:
                    state['phase']='launching';persist()
                    launch(hours=60,maps=30)
                    state.update(phase='launched',tournament=paired.read(ROOT/'build/profile-tournament-latest.json'))
                    persist();return
            persist()
            time.sleep(10)
    except BaseException as exc:
        state.update(phase='needs_attention',error=repr(exc));persist();raise
    finally:
        batch.set_awake(False)


if __name__=='__main__':
    raise SystemExit('Personality tournaments are retired. Use Start Autoplay.ps1 for the single baseline bot.')
