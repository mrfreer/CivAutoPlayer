"""Two serial unchanged-policy replays; diagnose a real operation before changing it."""
from pathlib import Path
from datetime import datetime,timezone
import json,os,shutil,subprocess,sys,time,collections
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import batch,paired_comparison as paired
from launch_attacking_12hour import free_commit
from tools.run_quick_selection_comparison import audit

def completion_status(root, returncode):
    """A clean supervisor exit is not proof that the planned replays finished."""
    plan=paired.read(root/'plan.json')
    report=paired.read(root/'comparison-report.json') if (root/'comparison-report.json').exists() else {}
    jobs=[]
    for job in plan['jobs']:
        path=root/'jobs'/job['job_id']/'result.json'
        result=paired.read(path) if path.exists() else {}
        summary=result.get('summary') or {}
        exact=(result.get('outcome')=='horizon'
               and result.get('completed_turns')==plan['turns']
               and summary.get('horizon_exact') is True)
        jobs.append(dict(job=job['job_id'],outcome=result.get('outcome','pending'),
            reason=result.get('reason'),completed_turns=result.get('completed_turns',0),
            horizon_reached=exact))
    issues=[]
    if returncode!=0:issues.append('supervisor_failed')
    if not jobs:issues.append('no_planned_jobs')
    if not report.get('complete'):issues.append('comparison_incomplete')
    if not report.get('all_starts_matched'):issues.append('starts_not_verified')
    if not all(j['horizon_reached'] for j in jobs):issues.append('planned_horizon_not_reached')
    return dict(phase='needs_attention' if issues else 'finished',exit_code=returncode,
        games=len(jobs),games_recorded=sum(j['outcome']!='pending' for j in jobs),
        games_at_horizon=sum(j['horizon_reached'] for j in jobs),
        completion_issues=issues,job_results=jobs)


def main():
    import argparse
    parser=argparse.ArgumentParser();group=parser.add_mutually_exclusive_group()
    group.add_argument('--escort-fix',action='store_true');group.add_argument('--wait-reasons',action='store_true')
    group.add_argument('--trace',action='store_true',help='Eight-turn raw-slot/input diagnostic, unchanged tactics')
    parser.add_argument('--repeat',action='store_true',help='Explicit new run after a terminal receipt; preserves old experiment')
    args=parser.parse_args()
    label='campaign-raw-trace-probe' if args.trace else 'campaign-wait-reasons-probe' if args.wait_reasons else 'escort-followthrough-probe' if args.escort_fix else 'attack-operation-probe'
    horizon=8 if args.trace else 20
    max_seconds=1800 if args.trace else 900
    latest=ROOT/'build'/f'{label}-latest.json'
    if latest.exists():
        previous=paired.read(latest)
        if not args.repeat or previous.get('phase') not in ('finished','needs_attention'):
            raise RuntimeError('Probe already registered; inspect it before explicitly repeating a terminal run')
    if free_commit()<2*1024**3:raise RuntimeError('Need 2 GiB commit reserve')
    survey=paired.read(ROOT/'build/attack-operation-survey-latest.json')
    row=next(r for r in survey['rows'] if r.get('qualified'))
    binary=ROOT/('dist-campaign-trace' if args.trace else 'dist-campaign-wait-reasons' if args.wait_reasons else 'dist-escort-followthrough' if args.escort_fix else 'dist-sustained-army')/'Civ Auto Player.exe'
    checks=audit(binary,log_name='campaign-trace-full-tests.log' if args.trace else 'campaign-wait-reasons-full-tests.log' if args.wait_reasons else 'escort-followthrough-full-tests.log' if args.escort_fix else 'sustained-army-full-tests.log',
                 extra_modules=('unit_roster','military_production','campaign')+(('city_viewport',) if args.escort_fix or args.wait_reasons or args.trace else ())+(('campaign_trace',) if args.trace else ()))
    package=Path(paired.read(ROOT/'build/roster-followthrough-candidate.json')['folder'])
    root=ROOT/'comparisons'/(label+'-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    paired.prepare(root,[Path(row['source'])],turns=horizon,profile_a='army-aggressive',profile_b='army-aggressive')
    controller=root/'controller';controller.mkdir()
    for p in ROOT.glob('*.py'):shutil.copy2(p,controller/p.name)
    (root/'TELEMETRY_LOCAL_ONLY').write_text('Local diagnostic replay only. No uploads.\n')
    paired.write(root/'protocol.json',dict(kind='unchanged_policy_operation_probe',survey=survey['output'],start=row,
        controller_fix='raw unit slots, before/after input evidence and explicit withdrawal strength; unchanged tactics' if args.trace else 'explicit campaign wait/defer reasons; retains escort fix, no tactical changes' if args.wait_reasons else 'verified city viewport and bounded roster retry' if args.escort_fix else None,
        historical_control='escort-followthrough-probe-20261101T233527Z' if args.wait_reasons else 'attack-operation-probe-20261101T182836Z' if args.escort_fix else None,
        games=2,horizon=horizon,workers=1,variant='control',profile='army-aggressive',audit=checks,
        raw_trace=args.trace,
        objective='Trace recruited units through assembly, launch, attack orders, observed ownership and retention.',
        limits='First qualifying surveyed start; not representative. A/A, not treatment efficacy. Orders are not verified combat. '
               'No treaty changes or larger-force requirement. The turn horizon may censor an ongoing operation. Extra diagnostic reads/capture can alter timing.',
        stop=f'{max_seconds//60} minutes per game, 5 minutes without native progress; STOP file or low-memory safeguard; no retries.',
        bot_sha256=paired.digest(binary),source_sha256={p.name:paired.digest(p) for p in controller.glob('*.py')}))
    state=dict(output=str(root),phase='starting',games=2,horizon=horizon,local_only=True)
    def persist():paired.write(latest,state);paired.write(root/'session.json',state)
    persist();proc=None
    try:
        batch.set_awake(True)
        command=[sys.executable,str(controller/'paired_comparison.py'),'run','--output',str(root),'--bot',str(binary),
            '--dosbox',str(package/'dosbox/DOSBox.exe'),'--base-config',str(package/'dosbox-base.conf'),
            '--game-dir',str(package/'game'),'--glyph-template',str(package/'comparison-glyphs.json'),
            '--background-window','--max-seconds',str(max_seconds),'--stall-seconds','300']
        with (root/'runner.log').open('w') as log:
            proc=subprocess.Popen(command,cwd=controller,stdout=log,stderr=subprocess.STDOUT,
                env=dict(os.environ,OPENBLAS_NUM_THREADS='1',CIV_CAMPAIGN_TRACE='1' if args.trace else '0'),creationflags=subprocess.CREATE_NO_WINDOW)
            state.update(phase='running',pid=proc.pid);persist()
            while proc.poll() is None:
                if free_commit()<512*1024**2:(root/'STOP').touch()
                time.sleep(2)
        results=[]
        for p in root.glob('jobs/*/attempt/episodes/*/events.jsonl'):
            events=[json.loads(l) for l in p.read_text().splitlines()]
            relevant=[e for e in events if e['type'].startswith(('campaign_','capture_','opportunistic_assault'))]
            blocked=[e for e in relevant if e['type']=='campaign_order_blocked']
            results.append(dict(job=p.parents[3].name,counts=dict(collections.Counter(e['type'] for e in relevant)),
                blocked_reason_events=dict(collections.Counter(e['reason'] for e in blocked)),
                blocked_unit_turns={reason:len({(e['turn'],e['unit_id']) for e in blocked if e['reason']==reason})
                    for reason in sorted({e['reason'] for e in blocked})},events=relevant))
        paired.write(root/'operation-trace.json',results)
        state.update(completion_status(root,proc.returncode),
                     results=[{k:v for k,v in r.items() if k!='events'} for r in results]);persist()
    finally:
        if proc and proc.poll() is None:(root/'STOP').touch()
        batch.set_awake(False)

if __name__=='__main__':main()
