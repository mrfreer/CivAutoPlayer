"""Local matched-start founder-counting trial; bounded unattended execution."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import batch
import gamestate
import paired_comparison as paired
from launch_attacking_12hour import free_commit
from tools.gameplay_scorecard import comparison, VERSION
from tools.run_quick_selection_comparison import audit


def main():
    latest=ROOT/'build/founder-counting-trial-latest.json'
    if latest.exists():
        raise RuntimeError('Trial already registered; retain results and explicitly plan a new trial')
    reserve=free_commit()
    if reserve<2*1024**3 or shutil.disk_usage(ROOT).free<4*1024**3:
        raise RuntimeError('Insufficient memory/disk reserve')
    workers=2 if reserve>=3*1024**3 else 1
    package=Path(paired.read(ROOT/'build/roster-followthrough-candidate.json')['folder'])
    binary=ROOT/'dist-founder-counting/Civ Auto Player.exe'
    checks=audit(binary,log_name='founder-counting-full-tests.log',extra_modules=('unit_roster',))
    root=ROOT/'comparisons'/('founder-counting-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    root.mkdir();controller=root/'controller';controller.mkdir();(controller/'tools').mkdir()
    for path in ROOT.glob('*.py'):shutil.copy2(path,controller/path.name)
    for name in ('gameplay_scorecard.py','run_founder_counting_trial.py'):
        shutil.copy2(ROOT/'tools'/name,controller/'tools'/name)
    frozen={str(p.relative_to(controller)):paired.digest(p) for p in controller.rglob('*.py')}
    starts=Path(paired.read(ROOT/'build/early-scout-starts-latest.json')['output'])
    protocol=dict(version=VERSION,
        hypothesis='After four cities, counting actual founders instead of all Settlers improves sustained expansion.',
        arms={'A':'all living Settlers count toward later settlement commitments',
              'B':'after four cities, actual founder candidates count; assigned road/improvement workers excluded'},
        shared='Surprise Attack personality, early founding v2, reason logging, roster retry backoff, normal controller timing. '
               'No menu OCR cache, learned-policy changes or external brain.',
        workers=workers,games=4,maps=2,horizon=200,seeds=[23011,23012],
        primary='Sum owned cities at first periodic native elapsed ticks 0..199; exact endpoint 200.',
        safeguards='No lower survival and no >10% population or technology-count regression at observed turns 100 and 200. '
                   'Both valid matched pairs must improve city-turns and pass safeguards for this exploratory pilot to pass.',
        missing='Missing ticks not interpolated. Technical/unknown/interrupted endings censor pairs. '
                'Confirmed defeat has zero city utility from defeat tick; earlier gaps still invalidate.',
        mechanism='Production traces record winning rule, Settler constraints, actual/total/queued founders, '
                  'and candidate versus control choice on the identical observed context. Same-context differences are '
                  'mechanism evidence, not measured counterfactual game outcomes.',
        timing='90-minute wall cap per game; five-minute native-progress watchdog; two serial arms per map. '
               f'At most roughly {6//workers} hours wall time plus startup/cleanup. '
               'Use one worker with 2-3 GiB initial commit reserve, two with at least 3 GiB. Root STOP propagates.',
        limits='Two familiar ordinary archived starts at native turn 2, not independent holdouts. '
               'Later game trajectories can diverge despite matched starts. Changes may receive little coverage before '
               'the fourth city; report that explicitly. No automatic retries, training, uploads, server changes or promotion.',
        source_sha256=frozen,bot_sha256=paired.digest(binary),audit=checks)
    paired.write(root/'protocol.json',protocol)
    (root/'TELEMETRY_LOCAL_ONLY').write_text('Local founder-counting trial; no uploads or training.\n')
    session=dict(output=str(root),phase='starting',started=datetime.now(timezone.utc).isoformat(),
        workers=workers,games=4,horizon=200,bot_sha256=protocol['bot_sha256'],audit=checks,
        local_only=True,protocol=str(root/'protocol.json'))
    def persist():paired.write(root/'session.json',session);paired.write(latest,session)
    children=[];persist()
    try:
        batch.set_awake(True)
        for index in (1,2):
            if children and workers==1:
                while children[-1][0].poll() is None:
                    if (root/'STOP').exists() or free_commit()<512*1024**2:
                        (children[-1][2]/'STOP').touch()
                    time.sleep(2)
            if (root/'STOP').exists():break
            if free_commit()<1024**3:raise RuntimeError('Memory reserve exhausted before next map')
            start=starts/f'start-{index:02d}'
            snap=gamestate.Snapshot((start/'snapshot.bin').read_bytes())
            if snap.native_turn!=2 or len(snap.cities(1))!=1:
                raise RuntimeError('Need ordinary one-city native-turn-2 start')
            folder=root/f'map-{index:02d}'
            plan=paired.prepare(folder,[start/'CIVIL0.SVE'],turns=200,
                profile_a='surprise-attack',profile_b='surprise-attack',variant_b='actual_founders')
            if index==2:plan['jobs'].reverse()
            for job in plan['jobs']:job['seed']=23010+index
            paired.write(folder/'plan.json',plan)
            (folder/'TELEMETRY_LOCAL_ONLY').write_text('Local comparison; no uploads or training.\n')
            command=[sys.executable,str(controller/'paired_comparison.py'),'run','--output',str(folder),
                '--bot',str(binary),'--dosbox',str(package/'dosbox/DOSBox.exe'),
                '--base-config',str(package/'dosbox-base.conf'),'--game-dir',str(package/'game'),
                '--glyph-template',str(package/'comparison-glyphs.json'),'--background-window',
                '--max-seconds','5400','--stall-seconds','300']
            log=(folder/'runner.log').open('w')
            proc=subprocess.Popen(command,cwd=controller,stdout=log,stderr=subprocess.STDOUT,
                env=dict(os.environ,OPENBLAS_NUM_THREADS='1'),creationflags=subprocess.CREATE_NO_WINDOW)
            children.append((proc,log,folder))
            session.update(phase='running',pids=[p.pid for p,_,_ in children]);persist()
        session.update(phase='running',pids=[p.pid for p,_,_ in children]);persist()
        print(json.dumps(session),flush=True)
        while any(p.poll() is None for p,_,_ in children):
            if (root/'STOP').exists() or free_commit()<512*1024**2:
                for _,_,folder in children:(folder/'STOP').touch()
            time.sleep(2)
        reports=[]
        for child,_,folder in children:
            report=comparison(folder,200);mechanism=[]
            for events in folder.glob('jobs/*/attempt/episodes/*/events.jsonl'):
                reasons=[]
                for e in map(json.loads,events.read_text().splitlines()):
                    if e.get('type')=='decision':
                        trace=e.get('trace',{})
                        if trace.get('rules_explanation'):reasons.append(trace['rules_explanation'])
                mechanism.append(dict(episode=str(events.parent),explained_decisions=len(reasons),
                    candidate_eligible_contexts=sum(r['expansion']['counting_actual_founders'] for r in reasons),
                    same_context_changed_picks=sum(r.get('founder_counting_changed_pick',False) for r in reasons)))
            report['mechanism']=mechanism
            paired.write(folder/'gameplay-scorecard.json',report)
            reports.append(dict(map=folder.name,exit_code=child.returncode,**report))
        session.update(phase='finished',finished=datetime.now(timezone.utc).isoformat(),reports=reports,
            valid_pairs=sum(r['valid_pairs'] for r in reports),
            pilot_passed=len(reports)==2 and all(r['pilot_passed'] and r['exit_code']==0 for r in reports))
        lines=['# Founder-counting gameplay trial','',f"Valid pairs: {session['valid_pairs']}/2. Pilot gate passed: {session['pilot_passed']}.",'',
            '| Map | Arm | Outcome | City-turns | Usable |','|---|---|---|---:|---|']
        for report in reports:
            for run in report['runs']:
                s=run['score'] or {}
                lines.append(f"| {report['map']} | {run['replica']} | {s.get('outcome','pending')} | {s.get('city_turns')} | {s.get('valid',False)} |")
        lines+=['','Each map/gameplay-scorecard.json contains survival, population/technology checkpoints, '
            'disorder, ownership evidence, technical exclusions and mechanism coverage. Two-map exploratory pilot; '
            'a candidate that never reaches four cities has no exposure to the new rule.',
            'All results local. No automatic retry or production promotion.']
        (root/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');persist()
    except BaseException as exc:
        session.update(phase='needs_attention',error=repr(exc));persist();raise
    finally:
        for proc,log,folder in children:
            if proc.poll() is None:
                (folder/'STOP').touch()
                try:proc.wait(timeout=40)
                except subprocess.TimeoutExpired:proc.terminate();proc.wait(timeout=10)
            log.close()
        batch.set_awake(False)


if __name__=='__main__':main()
