"""Bounded unattended A/B: current aggression versus sustained army production."""
from datetime import datetime,timezone
from pathlib import Path
import json,os,shutil,subprocess,sys,time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import batch
import paired_comparison as paired
from launch_attacking_12hour import free_commit
from tools.gameplay_scorecard import comparison
from tools.run_quick_selection_comparison import audit
import production


def retained_at_horizon(score):
    if not score or not score.get('valid'):return None
    if score.get('outcome')=='confirmed_defeat':return 0
    return len(score['ownership']['currently_held'])


def military_summary(folder):
    results=[]
    for p in folder.glob('jobs/*/attempt/episodes/*/events.jsonl'):
        events=[json.loads(l) for l in p.read_text().splitlines()]
        decisions=[e for e in events if e['type']=='decision']
        budgets=[e['trace']['army_budget'] for e in decisions if e.get('trace',{}).get('army_budget')]
        observations=[e['observation'] for e in events if e['type']=='observation' and e.get('periodic',True)]
        results.append(dict(job=p.parents[3].name,episode=str(p.parent),budget_decisions=len(budgets),
            proactive_selections=sum(e.get('trace',{}).get('winning_rule') in
                ('sustained_army_attacker','sustained_army_escort') for e in decisions),
            launched_parties=[e.get('members') for e in events if e['type']=='campaign_launched'],
            campaign_attack_orders=sum(e['type']=='campaign_attack_order' for e in events),
            decoded_member_disappearances=sum(e['type']=='campaign_unit_missing' for e in events),
            withdrawals=[e.get('reason') for e in events if e['type']=='campaign_withdrawal'],
            peak_attackers=max((sum(u['type'] in production.ATTACKERS
                for u in o.get('units',[])) for o in observations),default=0),
            limits='Selections/orders/decoded disappearances are not completed builds, verified combat or proven combat losses.'))
    return results


def main():
    latest=ROOT/'build/sustained-army-trial-latest.json'
    if latest.exists():raise RuntimeError('Trial already registered; do not duplicate or erase results')
    reserve=free_commit()
    if reserve<2*1024**3 or shutil.disk_usage(ROOT).free<4*1024**3:raise RuntimeError('Insufficient memory/disk reserve')
    workers=2 if reserve>=3*1024**3 else 1
    package=Path(paired.read(ROOT/'build/roster-followthrough-candidate.json')['folder'])
    binary=ROOT/'dist-sustained-army/Civ Auto Player.exe'
    checks=audit(binary,log_name='sustained-army-full-tests.log',extra_modules=('unit_roster','military_production','campaign'))
    root=ROOT/'comparisons'/('sustained-army-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    root.mkdir();controller=root/'controller';controller.mkdir();(controller/'tools').mkdir()
    for p in ROOT.glob('*.py'):shutil.copy2(p,controller/p.name)
    for name in ('gameplay_scorecard.py','run_sustained_army_trial.py'):shutil.copy2(ROOT/'tools'/name,controller/'tools'/name)
    starts=Path(paired.read(ROOT/'build/early-scout-starts-latest.json')['output'])
    protocol=dict(hypothesis='Sustained army production increases combat-corroborated enemy cities captured and still held.',
        arms={'A':'current Army Aggressive production and launch minimum one attacker/one escort',
              'B':'one size-ranked eligible producer, empire target four attackers/two surplus escorts, launch minimum four/two'},
        shared='Army Aggressive profile, founding v2, normal support/garrison/project/scout checks, input timing, '
               'city-roster backoff and reason logging. Actual-founder counting and menu OCR cache are off.',
        mechanics='Living and other cities queued units count toward budget; exclude scouts and stale identities. '
                  'Keep guards. Quiet supported size-two-plus cities eligible; size is a capacity proxy, not shield income. '
                  'Production refills losses; replacements are reserves for later assembly, not guaranteed in-march reinforcements. '
                  'The existing 50-turn assembly budget and eight-turn no-progress withdrawal remain shared.',
        maps=2,games=4,workers=workers,horizon=200,seeds=[24011,24012],
        objective='Compare combat-corroborated distinct enemy-city conquests still held at the endpoint. '
                  'Founding, huts, barbarian cities and recaptures are not conquests for this metric.',
        gate='All pairs valid, no worse retained-conquest count in either pair, higher total retained conquests with at '
             'least one candidate conquest. No survival regression, no >10% city-turn regression, and existing '
             '10% population/technology checkpoint safeguards. Zero conquests is not a success.',
        limits='Two familiar ordinary native-turn-2 starts; exploratory pilot, not independent holdout or statistical proof. '
               'Later trajectories can diverge. Record zero exposure, failures, army sizes and withdrawals. No automatic retries.',
        timing=f'90 minutes per game; five-minute native-progress watchdog; maximum roughly {6//workers} hours plus cleanup. '
               'Root STOP stops only owned workers; keep Windows signed in and unlocked. Runner keeps Windows awake.',
        source_sha256={str(p.relative_to(controller)):paired.digest(p) for p in controller.rglob('*.py')},
        audit=checks,bot_sha256=paired.digest(binary),local_only=True)
    paired.write(root/'protocol.json',protocol)
    (root/'TELEMETRY_LOCAL_ONLY').write_text('Local controlled army pilot; no uploads, training or server changes.\n')
    session=dict(output=str(root),phase='starting',started=datetime.now(timezone.utc).isoformat(),workers=workers,
        games=4,horizon=200,profile='army-aggressive',bot_sha256=protocol['bot_sha256'],audit=checks,local_only=True)
    def persist():paired.write(root/'session.json',session);paired.write(latest,session)
    children=[];persist()
    try:
        batch.set_awake(True)
        for index in (1,2):
            if children and workers==1:
                while children[-1][0].poll() is None:
                    if (root/'STOP').exists() or free_commit()<512*1024**2:(children[-1][2]/'STOP').touch()
                    time.sleep(2)
            if (root/'STOP').exists():break
            if free_commit()<1024**3:raise RuntimeError('Memory reserve exhausted before next map')
            folder=root/f'map-{index:02d}'
            plan=paired.prepare(folder,[starts/f'start-{index:02d}/CIVIL0.SVE'],turns=200,
                profile_a='army-aggressive',profile_b='army-aggressive',variant_b='sustained_army')
            if index==2:plan['jobs'].reverse()
            for job in plan['jobs']:job['seed']=24010+index
            paired.write(folder/'plan.json',plan)
            (folder/'TELEMETRY_LOCAL_ONLY').write_text('Local army comparison; no uploads or training.\n')
            command=[sys.executable,str(controller/'paired_comparison.py'),'run','--output',str(folder),
                '--bot',str(binary),'--dosbox',str(package/'dosbox/DOSBox.exe'),
                '--base-config',str(package/'dosbox-base.conf'),'--game-dir',str(package/'game'),
                '--glyph-template',str(package/'comparison-glyphs.json'),'--background-window',
                '--max-seconds','5400','--stall-seconds','300']
            log=(folder/'runner.log').open('w');p=subprocess.Popen(command,cwd=controller,stdout=log,stderr=subprocess.STDOUT,
                env=dict(os.environ,OPENBLAS_NUM_THREADS='1'),creationflags=subprocess.CREATE_NO_WINDOW)
            children.append((p,log,folder));session.update(phase='running',pids=[p.pid for p,_,_ in children]);persist()
        print(json.dumps(session),flush=True)
        while any(p.poll() is None for p,_,_ in children):
            if (root/'STOP').exists() or free_commit()<512*1024**2:
                for _,_,f in children:(f/'STOP').touch()
            time.sleep(2)
        reports=[];deltas=[];guards=[]
        for p,_,folder in children:
            report=comparison(folder,200);report['military']=military_summary(folder)
            pair=report['pairs'][0]
            if pair['valid']:
                a=next(r['score'] for r in report['runs'] if r['replica']=='A')
                b=next(r['score'] for r in report['runs'] if r['replica']=='B')
                delta=retained_at_horizon(b)-retained_at_horizon(a)
                safe=pair['safeguards_passed'] and b['city_turns']>=.9*a['city_turns']
                deltas.append(delta);guards.append(safe)
                report['offense_comparison']=dict(retained_conquest_delta=delta,gameplay_safeguards_passed=safe)
            paired.write(folder/'gameplay-scorecard.json',report)
            reports.append(dict(map=folder.name,exit_code=p.returncode,**report))
        passed=(len(deltas)==2 and all(d>=0 for d in deltas) and sum(deltas)>0 and all(guards)
                and all(r['exit_code']==0 for r in reports))
        session.update(phase='finished',finished=datetime.now(timezone.utc).isoformat(),reports=reports,
                       valid_pairs=len(deltas),offense_pilot_passed=passed);persist()
        lines=['# Sustained-army trial','',f'Valid pairs: {len(deltas)}/2. Offense pilot gate passed: {passed}.','',
            '| Map | Arm | Outcome | City-turns | Retained conquests |','|---|---|---|---:|---:|']
        for r in reports:
            for run in r['runs']:
                s=run['score'] or {};lines.append(f"| {r['map']} | {run['replica']} | {s.get('outcome','pending')} | {s.get('city_turns')} | {retained_at_horizon(s)} |")
        lines+=['','Raw scorecards include technical exclusions, ownership proof, armies launched and mechanism coverage. '
                'Orders and decoded missing units are not proof of combat. Two-map exploratory pilot; no victory claim.',
                'No uploads, training, server changes or automatic promotion.']
        (root/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    except BaseException as exc:session.update(phase='needs_attention',error=repr(exc));persist();raise
    finally:
        for p,log,folder in children:
            if p.poll() is None:
                (folder/'STOP').touch()
                try:p.wait(timeout=40)
                except subprocess.TimeoutExpired:p.terminate();p.wait(timeout=10)
            log.close()
        batch.set_awake(False)


if __name__=='__main__':main()
