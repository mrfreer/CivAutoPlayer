"""Eight fresh games, two workers, ten-hour wall-clock cap; no retries."""
from pathlib import Path
from datetime import datetime, timezone
import argparse, json, os, shutil, subprocess, sys, time
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import batch
from launch_attacking_12hour import free_commit, save
from tools.run_quick_selection_comparison import audit

def read(path):
    return json.loads(path.read_text())

def prepare():
    latest=ROOT/'build/escort-endurance-latest.json'
    if latest.exists() and read(latest)['phase'] in ('prepared','running','stopping'):
        raise RuntimeError('Existing endurance run requires inspection')
    if free_commit()<3*1024**3 or shutil.disk_usage(ROOT).free<6*1024**3:
        raise RuntimeError('Need 3 GiB commit and 6 GiB disk reserve')
    binary=ROOT/'dist-escort-coordination/Civ Auto Player.exe'
    checks=audit(binary,log_name='escort-coordination-full-tests.log',
        extra_modules=('campaign','campaign_trace','city_viewport','unit_roster','military_production','gamestate','unit_readiness'))
    package=Path(read(ROOT/'build/roster-followthrough-candidate.json')['folder'])
    import paired_comparison as paired
    for name,expected in read(package/'package-manifest.json')['sha256'].items():
        if paired.digest(package/name)!=expected:raise RuntimeError('Package changed: '+name)
    root=ROOT/'batches'/('escort-endurance-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    root.mkdir(parents=True);controller=root/'controller';controller.mkdir()
    for p in ROOT.glob('*.py'):shutil.copy2(p,controller/p.name)
    (controller/'tools').mkdir()
    shutil.copy2(Path(__file__),controller/'tools'/Path(__file__).name)
    shutil.copy2(ROOT/'tools/run_quick_selection_comparison.py',controller/'tools/run_quick_selection_comparison.py')
    shutil.copy2(ROOT/'tools/run_controller_speed_benchmark.py',controller/'tools/run_controller_speed_benchmark.py')
    (root/'bin').mkdir();shutil.copy2(binary,root/'bin'/binary.name)
    for i in range(1,9):
        worker=root/f'game-{i:02d}';worker.mkdir()
        shutil.copytree(package/'game',worker/'game')
        if any(p.suffix.upper() in ('.SVE','.MAP') for p in (worker/'game').iterdir()):
            raise RuntimeError('Fresh game directory contains saves')
        glyphs=worker/'appdata/CivAutoPlayer/glyphs.json';glyphs.parent.mkdir(parents=True)
        shutil.copy2(package/'comparison-glyphs.json',glyphs)
        (worker/'trials').mkdir()
    protocol=dict(games=8,workers=2,max_hours=10,per_game_seconds=9000,stall_seconds=600,
        profile='army-aggressive',difficulty='prince',start='new_game',retries=0,
        environment=dict(CIV_ESCORT_COORDINATION='1',CIV_CAMPAIGN_TRACE='1'),
        bot=str(root/'bin'/binary.name),bot_sha256=paired.digest(binary),audit=checks,
        package=str(package),latest=str(latest),local_only=True,
        design='Single-policy endurance run, fresh games. No superiority inference or automatic promotion.',
        source_sha256={str(p.relative_to(controller)):paired.digest(p) for p in controller.rglob('*.py')})
    save(root/'protocol.json',protocol)
    (root/'TELEMETRY_LOCAL_ONLY').write_text('Local evaluation. No uploads or training.\n')
    state=dict(output=str(root),phase='prepared',games=8,workers=2)
    save(root/'session.json',state);save(latest,state)
    return root

def run(root):
    protocol=read(root/'protocol.json');state=read(root/'session.json')
    if state['phase']!='prepared':raise RuntimeError('Run already started')
    import hashlib
    if hashlib.sha256(Path(protocol['bot']).read_bytes()).hexdigest()!=protocol['bot_sha256']:
        raise RuntimeError('Frozen binary changed')
    package=Path(protocol['package']);deadline=time.time()+36000
    state.update(phase='running',pid=os.getpid(),started=datetime.now(timezone.utc).isoformat(),
        deadline_utc=datetime.fromtimestamp(deadline,timezone.utc).isoformat())
    active=[];pending=list(range(1,9));results=[];reason=None
    def persist():
        state.update(active_games=[i for i,p,l in active],pending_games=pending,results=results,
            updated=datetime.now(timezone.utc).isoformat())
        save(root/'session.json',state);save(Path(protocol['latest']),state)
        (root/'PROGRESS.md').write_text('# Escort endurance\n\n'+
            f"Phase: {state['phase']}. Recorded games: {len(results)}/8. Active: {state['active_games']}.\n\n"+
            '\n'.join(f"- Game {r['game']}: {r['outcome']}, {r['reason']}, {r['turns']} turns" for r in results)+
            '\n\nCreate a STOP file here to stop the run. Live progress: game-*/trials/attempt-0001/status.json.\n')
    try:
        batch.set_awake(True);persist()
        while pending or active:
            if not reason:
                if (root/'STOP').exists():reason='user_stop'
                elif time.time()>=deadline:reason='overall_time_limit'
                elif free_commit()<1024**3:reason='memory_reserve'
                elif shutil.disk_usage(root).free<3*1024**3:reason='disk_reserve'
            if reason:
                state.update(phase='stopping',stop_reason=reason)
                pending.clear()
                for i,p,l in active:(root/f'game-{i:02d}/trials/STOP').touch()
            while pending and len(active)<2 and not reason:
                i=pending.pop(0);worker=root/f'game-{i:02d}'
                command=[sys.executable,str(root/'controller/batch.py'),'--output',str(worker/'trials'),
                    '--games','1','--max-attempts','1','--turns','0','--max-hours',str(max(.001,(deadline-time.time())/3600)),
                    '--max-seconds','9000','--stall-seconds','600','--split','eval','--seed',str(42000+i),
                    '--difficulty','prince','--bot-profile','army-aggressive','--background-window',
                    '--bot',protocol['bot'],'--dosbox',str(package/'dosbox/DOSBox.exe'),
                    '--base-config',str(package/'dosbox-base.conf'),'--game-dir',str(worker/'game')]
                env=dict(os.environ,**protocol['environment'],OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',
                    MKL_NUM_THREADS='1',LOCALAPPDATA=str(worker/'appdata'))
                log=(worker/'supervisor.log').open('w')
                proc=subprocess.Popen(command,cwd=root/'controller',env=env,stdout=log,stderr=subprocess.STDOUT,
                    creationflags=subprocess.CREATE_NO_WINDOW)
                active.append((i,proc,log));persist()
            for i,p,l in list(active):
                if p.poll() is None:continue
                l.close();path=root/f'game-{i:02d}/trials/attempt-0001/result.json'
                r=read(path) if path.exists() else {}
                results.append(dict(game=i,exit_code=p.returncode,outcome=r.get('outcome','technical_failure'),
                    reason=r.get('reason','missing_result'),turns=r.get('completed_turns',0)))
                active.remove((i,p,l))
            persist()
            if active:time.sleep(5)
        state.update(phase='finished' if len(results)==8 and not any(r['outcome']=='technical_failure' for r in results)
                     else 'needs_attention',finished=datetime.now(timezone.utc).isoformat());persist()
    except BaseException as exc:
        state.update(phase='needs_attention',error=repr(exc));persist();raise
    finally:
        for i,p,l in active:
            (root/f'game-{i:02d}/trials/STOP').touch()
            try:p.wait(timeout=45)
            except subprocess.TimeoutExpired:subprocess.run(['taskkill','/PID',str(p.pid),'/T','/F'],capture_output=True)
            l.close()
        batch.set_awake(False)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--run',type=Path);args=parser.parse_args()
    if args.run:run(args.run.resolve())
    else:print(prepare())
