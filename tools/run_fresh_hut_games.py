"""One bounded local baseline game using a snapshot of current source."""
from pathlib import Path
from datetime import datetime,timezone
from types import SimpleNamespace
import sys,os,shutil,json,argparse
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import batch,paired_comparison as paired,bot_profiles
from launch_attacking_12hour import free_commit

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--hut-screen-audit',action='store_true')
    parser.add_argument('--civilization',choices=('Greeks','Egyptians','Romans'),default='Greeks')
    parser.add_argument('--difficulty',choices=('chieftain','warlord','prince','king','emperor'),default='warlord')
    parser.add_argument('--turns',type=int,default=60)
    parser.add_argument('--max-seconds',type=int,default=1800)
    options=parser.parse_args()
    if not 1<=options.turns<=1000:parser.error('Choose 1 to 1000 turns')
    if not 60<=options.max_seconds<=28800:parser.error('Choose 60 to 28800 seconds')
    pointer=ROOT/'build/baseline-session.json'
    if pointer.exists() and paired.read(pointer).get('phase') not in ('finished','needs_attention'):
        raise RuntimeError('Review the existing baseline session before starting another')
    if free_commit()<2*1024**3:raise RuntimeError('Need 2 GiB headroom for one worker')
    package=Path(paired.read(ROOT/'build/worker-package-latest.json')['folder'])
    folder=ROOT/'comparisons'/('baseline-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
    folder.mkdir();source=folder/'source';source.mkdir()
    (folder/'TELEMETRY_LOCAL_ONLY').touch()
    for pattern in ('*.py','*.json'):
        for p in ROOT.glob(pattern):shutil.copy2(p,source/p.name)
    shutil.copytree(ROOT/'quiz_pics',source/'quiz_pics')
    receipt=dict(output=str(folder),phase='running',civilizations=[options.civilization],
        difficulty=options.difficulty,
        hut_screen_audit=options.hut_screen_audit,
        profile=bot_profiles.DEFAULT_PROFILE,exploration_policy='aggressive_tribal_villages',turns=options.turns,
        workers=1,max_seconds_per_game=options.max_seconds,results=[],
        source_sha256={p.name:paired.digest(p) for p in source.glob('*.py')},
        quiz_assets_sha256={str(p.relative_to(source)):paired.digest(p)
            for p in [source/'quiz_data.json', *sorted((source/'quiz_pics').glob('*.png'))]})
    def persist():
        paired.write(folder/'session.json',receipt)
        paired.write(ROOT/'build/fresh-hut-games-latest.json',receipt)
        paired.write(pointer,receipt)
    persist();print(folder,flush=True);batch.set_awake(True)
    try:
        for index,civilization in enumerate(receipt['civilizations'],1):
            if (folder/'STOP').exists():break
            job=folder/civilization.lower();job.mkdir()
            paired.copy_game_assets(package/'game',job/'game')
            glyph=job/'appdata/CivAutoPlayer/glyphs.json';glyph.parent.mkdir(parents=True)
            shutil.copyfile(package/'comparison-glyphs.json',glyph)
            args=SimpleNamespace(bot=source/'civbot.py',dosbox=package/'dosbox/DOSBox.exe',
                base_config=package/'dosbox-base.conf',game_dir=job/'game',stop=folder/'STOP',
                turns=options.turns,seed=58100+index,difficulty=options.difficulty,split='eval',brain=None,brain_cpu=False,
                production_memory=None,background_window=True,bot_profile=bot_profiles.DEFAULT_PROFILE,
                civilization=civilization,exploration_policy='aggressive_tribal_villages',
                max_seconds=options.max_seconds,stall_seconds=180,
                bot_environment=dict(LOCALAPPDATA=str(job/'appdata'),OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',
                    CIV_HUT_SCREEN_AUDIT='1' if options.hut_screen_audit else '0'))
            receipt['active']=civilization;persist()
            result=batch.run_attempt(args,job/'attempt',1)
            receipt['results'].append(dict(civilization=civilization,**result));persist()
            if result['reason'] in ('startup_failed','civilization_verification_failed'):break
        receipt.update(phase='finished',active=None);persist()
    except BaseException as exc:
        receipt.update(phase='needs_attention',error=repr(exc));persist();raise
    finally:batch.set_awake(False)

if __name__=='__main__':main()
