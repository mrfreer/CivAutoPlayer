"""Local bounded endurance and attack-position validation of one frozen build."""
from pathlib import Path
from datetime import datetime, timezone
import argparse
import json
import os
import shutil
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import batch
import paired_comparison as paired
from launch_attacking_12hour import free_commit
from tools.run_attack_operation_probe import completion_status
from tools.run_quick_selection_comparison import audit
from tools.run_sustained_army_trial import military_summary
from tools.gameplay_scorecard import comparison


def prepare():
    if free_commit()<3*1024**3 or shutil.disk_usage(ROOT).free<6*1024**3:
        raise RuntimeError('Need 3 GiB commit and 6 GiB disk reserve')
    latest=ROOT/'build/large-validation-latest.json'
    if latest.exists() and paired.read(latest)['phase'] in ('prepared','running','stopping'):
        raise RuntimeError('An existing large validation needs inspection first')
    binary=ROOT/'dist-campaign-wait-reasons/Civ Auto Player.exe'
    checks=audit(binary,log_name='campaign-wait-reasons-full-tests.log',
        extra_modules=('campaign','city_viewport','unit_roster','military_production','gamestate','unit_readiness'))
    package=Path(paired.read(ROOT/'build/roster-followthrough-candidate.json')['folder'])
    manifest=paired.read(package/'package-manifest.json')
    for name,expected in manifest['sha256'].items():
        if paired.digest(package/name)!=expected:raise RuntimeError('Package changed: '+name)
    early=Path(paired.read(ROOT/'build/early-scout-starts-latest.json')['output'])
    late=next(r for r in paired.read(ROOT/'build/attack-operation-survey-latest.json')['rows'] if r.get('qualified'))
    root=ROOT/'comparisons'/('large-validation-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    root.mkdir();controller=root/'controller';controller.mkdir();(controller/'tools').mkdir()
    for p in ROOT.glob('*.py'):shutil.copy2(p,controller/p.name)
    for p in (ROOT/'tools').glob('*.py'):shutil.copy2(p,controller/'tools'/p.name)
    (root/'bin').mkdir();shutil.copy2(binary,root/'bin'/binary.name)
    suites=[]
    for i in range(4):
        name=('early-'+str(i+1)) if i<2 else ('attack-'+str(i-1))
        start=early/f'start-{i+1:02d}/CIVIL0.SVE' if i<2 else Path(late['source'])
        turns=200 if i<2 else 50
        plan=paired.prepare(root/name,[start],turns=turns,profile_a='army-aggressive',profile_b='army-aggressive')
        for job in plan['jobs']:job['seed']=32001+i
        if i%2:plan['jobs'].reverse()
        paired.write(root/name/'plan.json',plan)
        (root/name/'TELEMETRY_LOCAL_ONLY').write_text('Local validation. No uploads.\n')
        suites.append(dict(name=name,horizon=turns,max_seconds=5400 if i<2 else 3600))
    protocol=dict(output=str(root),latest=str(latest),games=8,workers=2,total_turn_budget=1000,
        max_hours=6,stall_seconds=300,suites=suites,package=str(package),
        bot=str(root/'bin'/binary.name),bot_sha256=paired.digest(binary),audit=checks,
        source_sha256={str(p.relative_to(controller)):paired.digest(p) for p in controller.rglob('*.py')},
        objective='Validate current controller endurance, campaign activation, launch, assault and retained ownership.',
        design='A/A: same Army Aggressive control policy. Two familiar early starts, plus two paired seeds on one familiar attack start. Not eight independent maps or a strategy comparison.',
        stopping='Two workers; 90 minutes per early game, 60 per attack replay, 5-minute native-progress watchdog, six-hour overall deadline. Stop active workers below 1 GiB commit or 3 GiB disk. No failed-game retries; a technical failure skips its remaining paired replica but other independent suites may run.',
        interpretation='Exact horizons, technical failures and defeats reported separately. Survival is not victory; orders are not verified combat. No automatic promotion.',local_only=True)
    paired.write(root/'protocol.json',protocol)
    (root/'TELEMETRY_LOCAL_ONLY').write_text('Local validation. No uploads, training or deployment.\n')
    state=dict(output=str(root),phase='prepared',games=8,workers=2,local_only=True)
    paired.write(root/'session.json',state);paired.write(latest,state)
    return root


def run(root):
    protocol=paired.read(root/'protocol.json');state=paired.read(root/'session.json')
    if state['phase']!='prepared':raise RuntimeError('Run already started; do not silently replay it')
    if paired.digest(Path(protocol['bot']))!=protocol['bot_sha256']:raise RuntimeError('Frozen binary changed')
    package=Path(protocol['package']);controller=root/'controller'
    deadline=time.time()+protocol['max_hours']*3600
    state.update(phase='running',pid=os.getpid(),started=datetime.now(timezone.utc).isoformat(),
                 deadline_utc=datetime.fromtimestamp(deadline,timezone.utc).isoformat(),suites={})
    active=[];pending=list(protocol['suites']);stopped=None
    def persist():
        rows=[]
        for suite in protocol['suites']:
            for path in sorted((root/suite['name']).glob('jobs/*/result.json')):
                r=paired.read(path);rows.append(dict(suite=suite['name'],job=path.parent.name,
                    outcome=r['outcome'],reason=r['reason'],turns=r['completed_turns']))
        state['recorded_games']=rows;state['games_recorded']=len(rows)
        state['active_suites']=[dict(name=s['name'],pid=p.pid) for p,log,s in active]
        state['updated']=datetime.now(timezone.utc).isoformat()
        paired.write(root/'session.json',state);paired.write(Path(protocol['latest']),state)
        lines=['# Large validation progress','',f"Phase: {state['phase']}. Recorded games: {len(rows)}/8.",
               f"Active suites: {', '.join(s['name'] for _,_,s in active) or 'none'}.",
               '', '| Suite | Job | Outcome | Reason | Turns |','|---|---|---|---|---:|']
        lines += [f"| {r['suite']} | {r['job']} | {r['outcome']} | {r['reason']} | {r['turns']} |" for r in rows]
        lines += ['', 'Create STOP in this directory to stop this batch. Per-suite jobs/*/attempt/status.json contains live turn progress.',
                  'Eight planned games, three distinct familiar starts. No strategy superiority or victory claim.']
        (root/'PROGRESS.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    try:
        batch.set_awake(True);persist()
        while active or pending:
            if not stopped:
                if (root/'STOP').exists():stopped='user_stop'
                elif time.time()>=deadline:stopped='overall_time_limit'
                elif free_commit()<1024**3:stopped='memory_reserve'
                elif shutil.disk_usage(root).free<3*1024**3:stopped='disk_reserve'
            if stopped:
                pending.clear();state.update(phase='stopping',stop_reason=stopped)
                for _,_,suite in active:(root/suite['name']/'STOP').touch()
            while pending and len(active)<protocol['workers'] and not stopped:
                suite=pending.pop(0);folder=root/suite['name']
                command=[sys.executable,str(controller/'paired_comparison.py'),'run','--output',str(folder),
                    '--bot',protocol['bot'],'--dosbox',str(package/'dosbox/DOSBox.exe'),
                    '--base-config',str(package/'dosbox-base.conf'),'--game-dir',str(package/'game'),
                    '--glyph-template',str(package/'comparison-glyphs.json'),'--background-window',
                    '--max-seconds',str(suite['max_seconds']),'--stall-seconds','300']
                log=(folder/'runner.log').open('w')
                p=subprocess.Popen(command,cwd=controller,stdout=log,stderr=subprocess.STDOUT,
                    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1'),creationflags=subprocess.CREATE_NO_WINDOW)
                active.append((p,log,suite))
            for p,log,suite in list(active):
                if p.poll() is None:continue
                log.close();folder=root/suite['name']
                state['suites'][suite['name']]=completion_status(folder,p.returncode)
                report=comparison(folder,suite['horizon']);report['military']=military_summary(folder)
                paired.write(folder/'gameplay-scorecard.json',report)
                active.remove((p,log,suite))
            persist()
            if active:time.sleep(5)
        state['phase']='finished' if len(state['suites'])==len(protocol['suites']) and all(
            s['phase']=='finished' for s in state['suites'].values()) else 'needs_attention'
        state['finished']=datetime.now(timezone.utc).isoformat();persist()
    except BaseException as exc:
        state.update(phase='needs_attention',error=repr(exc));persist();raise
    finally:
        for p,log,suite in active:
            (root/suite['name']/'STOP').touch()
            try:p.wait(timeout=45)
            except subprocess.TimeoutExpired:
                # Kill only this owned process tree, including its game and bot.
                subprocess.run(['taskkill','/PID',str(p.pid),'/T','/F'],capture_output=True)
            log.close()
        batch.set_awake(False)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--run',type=Path)
    args=ap.parse_args()
    if args.run:run(args.run.resolve())
    else:print(prepare())
