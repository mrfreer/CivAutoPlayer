"""Pre-registered, serial OCR-cache validation. No production promotion."""
import argparse
from datetime import datetime,timezone
import hashlib,json,os,shutil,statistics,subprocess,sys,time,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
FILES=['civbot.py','menus.py','ocr.py','production.py','gamestate.py','winio.py',
       'campaign.py','unit_roster.py','unit_selection.py','unit_readiness.py',
       'speed_prototypes.py','timing_profiler.py','tools/run_timing_baseline.py',__file__]


def read(p):return json.loads(Path(p).read_text())
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,v):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(v,indent=2));tmp.replace(p)
def hashes():return {str(Path(n).relative_to(ROOT) if Path(n).is_absolute() else n):digest(ROOT/n) for n in FILES}


def checks(root):
    from speed_prototypes import cached_menu_rows
    suite=unittest.defaultTestLoader.discover(str(ROOT),pattern='test_*.py',top_level_dir=str(ROOT))
    with cached_menu_rows(verify=True) as cache:
        result=unittest.TextTestRunner(verbosity=1).run(suite)
    report=dict(tests=result.testsRun,failures=len(result.failures),errors=len(result.errors),
                oracle=cache.stats(),passed=result.wasSuccessful() and cache.mismatches==0 and cache.checks>0)
    write(root/'correctness.json',report)
    if not report['passed']:raise SystemExit(1)


def summarize_job(folder):
    r=read(folder/'session.json');ep=next((folder/'episodes').glob('*'))
    events=[json.loads(l) for l in (ep/'events.jsonl').read_text().splitlines()]
    start=next(e for e in events if e['type']=='comparison_start_verified')
    clocks=[e for e in events if e['type']=='game_clock']
    target=start['native_turn']+r['turns']
    finish=next((e for e in clocks if e['native_turn']==target),None)
    active=(datetime.fromisoformat(finish['time'])-datetime.fromisoformat(start['time'])).total_seconds() if finish else None
    times=[datetime.fromisoformat(e['time']) for e in events]
    gap=max(((b-a).total_seconds() for a,b in zip(times,times[1:])),default=0)
    summary=read(ep/'summary.json')
    counts=summary['counts']
    decisions=[dict(kind=e.get('kind'),city=e.get('city'),options=e.get('options'),action=e.get('selected_action'))
               for e in events if e['type']=='decision']
    return dict(output=str(folder),passed=r.get('passed',False),reason=r.get('reason'),
                active_seconds=active,main_seconds=r['timing']['accounted_seconds'],
                start_fingerprint=start['state_sha256'],save_sha256=r['save_sha256'],map_sha256=r['map_sha256'],
                turns=r.get('completed_turns'),instrumentation=r['instrumentation'],seed=r['seed'],
                control_errors=r.get('control_errors',0),maximum_event_gap_seconds=gap,
                cache=r.get('menu_rows_cache_counts',{}),final=summary.get('final'),
                counts=counts,decisions=decisions,
                valid=bool(r.get('passed') and active is not None and active>0 and gap<=120
                           and not counts.get('focus_pause') and not counts.get('menu_cache_mismatch')))


def pair_result(a,b):
    matching=all(a[k]==b[k] for k in ('start_fingerprint','save_sha256','map_sha256','turns','seed'))
    valid=bool(a['valid'] and b['valid'] and matching and a['instrumentation']==b['instrumentation']=='disabled')
    return dict(valid=valid,starts_match=matching,control=a,candidate=b,
                reduction=1-b['active_seconds']/a['active_seconds'] if valid else None,
                final_metrics_equal=a['final']==b['final'],decision_sequences_equal=a['decisions']==b['decisions'])


def assess(pairs):
    valid=[p for p in pairs if p['result']['valid']]
    reductions=[p['result']['reduction'] for p in valid]
    by_position={position:[p['result']['reduction'] for p in valid if p['position']==position] for position in ('early','late')}
    complete=len(pairs)==6 and len(valid)==6
    passed=bool(complete and statistics.median(reductions)>=.05 and sum(x>0 for x in reductions)>=5
                and all(values and statistics.median(values)>0 for values in by_position.values()))
    return dict(complete=complete,passed_practical_gate=passed,valid_pairs=len(valid),
                median_reduction=statistics.median(reductions) if reductions else None,
                faster_pairs=sum(x>0 for x in reductions),
                per_position_median={k:statistics.median(v) if v else None for k,v in by_position.items()},
                limits='Practical pre-registered gate, not a universal speed claim or statistical proof across all games.')


def launch():
    from launch_attacking_12hour import free_commit
    if free_commit()<3*1024**3 or shutil.disk_usage(ROOT).free<4*1024**3:raise RuntimeError('Insufficient resource reserve')
    latest=ROOT/'build/menu-cache-validation-latest.json'
    if latest.exists() and read(latest).get('phase') not in ('finished','needs_attention'):raise RuntimeError('Existing validation is active')
    root=ROOT/'comparisons'/('menu-cache-validation-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    root.mkdir();(root/'runs').mkdir();(root/'TELEMETRY_LOCAL_ONLY').write_text('Local evaluation only. No uploads or training.\n')
    old=Path(read(ROOT/'build/viewport-selection-comparison-latest.json')['output'])
    starts={pos:old/f'position-{i:02d}/starts/start-01/CIVIL0.SVE' for i,pos in enumerate(('early','late'),1)}
    plan=dict(created=datetime.now(timezone.utc).isoformat(),source_sha256=hashes(),
              primary_metric='comparison_start_verified to exact target native clock, profiler disabled',
              repetitions=3,turns={'early':20,'late':3},per_job_seconds=600,
              correctness='Full regression suite with per-hit oracle, then separate three-turn live oracle',
              pass_gate='All six matched pairs valid, median saving >=5%, >=5/6 faster, positive median in each workload; zero control errors.',
              censoring='Stops, focus pauses, >120s event gaps, incomplete horizons and source changes invalidate a pair. Never count censoring as a win.',
              sources={p:dict(save=str(s),save_sha256=digest(s),map_sha256=digest(s.with_suffix('.MAP'))) for p,s in starts.items()},
              holdouts=[dict(save=str(ROOT/f'build/paired-aa-isolated-20261019/starts/start-{i:02d}/CIVIL0.SVE'),turns=20) for i in (2,3)],
              holdout_gate='Only if replication gate passes; both held-out pairs must be valid and faster. Archived saves are held out from this candidate test, not newly generated worlds.',
              promotion='Never auto-enable or rebuild the ordinary bot from this experiment.')
    write(root/'plan.json',plan)
    for name in FILES:
        source=ROOT/name;rel=source.relative_to(ROOT);dest=root/'audited-source'/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,dest)
    session=dict(output=str(root),phase='starting',pairs=[],jobs=[],local_only=True,started=datetime.now(timezone.utc).isoformat())
    write(root/'session.json',session);write(latest,session)
    with (root/'controller.log').open('w') as log:
        proc=subprocess.Popen([sys.executable,str(Path(__file__).resolve()),'--control',str(root)],cwd=ROOT,
                              stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
    session['pid']=proc.pid;write(root/'session.json',session);write(latest,session)
    print(json.dumps(session,indent=2))


def control(root):
    from launch_attacking_12hour import free_commit
    import batch
    plan=read(root/'plan.json');s=read(root/'session.json');s['pid']=os.getpid()
    latest=ROOT/'build/menu-cache-validation-latest.json'
    def persist():write(root/'session.json',s);write(latest,s)
    def frozen():
        if hashes()!=plan['source_sha256']:raise RuntimeError('Validation sources changed; do not mix versions')
    def run(command,logpath,stopfile=None,max_wall=900):
        frozen()
        if (root/'STOP').exists():raise RuntimeError('User stopped validation')
        with logpath.open('w') as log:
            proc=subprocess.Popen(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
            s['active_child_pid']=proc.pid;persist();began=time.monotonic()
            while proc.poll() is None:
                if (root/'STOP').exists() or free_commit()<512*1024**2 or time.monotonic()-began>max_wall:
                    if stopfile:stopfile.parent.mkdir(parents=True,exist_ok=True);stopfile.touch()
                    else:proc.terminate()
                    try:proc.wait(timeout=60)
                    except subprocess.TimeoutExpired:proc.terminate();proc.wait(timeout=10)
                    raise RuntimeError('Validation stopped or exhausted resource/time reserve')
                time.sleep(1)
        frozen()
        if proc.returncode:raise RuntimeError(f'Diagnostic failed; inspect {logpath}')
        s.pop('active_child_pid',None);persist()
    def job(name,position,arm,seed,turns,save=None,oracle=False):
        if free_commit()<2*1024**3:raise RuntimeError('Memory reserve too low for another trial')
        folder=root/'runs'/name;s.update(active_job=name,phase='oracle' if oracle else 'timed_trials');persist()
        cmd=[sys.executable,str(ROOT/'tools/run_timing_baseline.py'),'--position',position,'--turns',str(turns),
             '--max-seconds','600','--seed',str(seed),'--output',str(folder),'--no-profiler','--panel-cache',arm]
        if save:cmd+=['--save',str(save)]
        if oracle:cmd+=['--verify-cache']
        run(cmd,root/(name+'.log'),folder/'STOP',max_wall=720)
        row=summarize_job(folder);s['jobs'].append(dict(name=name,**row));persist()
        return row
    def pair(name,position,seed,turns,order,save=None):
        rows={}
        for arm in order:rows[arm]=job(name+'-'+arm,position,arm,seed,turns,save)
        result=pair_result(rows['control'],rows['rowscache'])
        entry=dict(name=name,position=position,order=order,seed=seed,result=result)
        return entry
    try:
        batch.set_awake(True);s['phase']='correctness';persist()
        run([sys.executable,str(Path(__file__).resolve()),'--checks',str(root)],root/'correctness.log',max_wall=900)
        s['correctness']=read(root/'correctness.json');persist()
        oracle=job('live-oracle','late','rowscache',17001,3,oracle=True)
        if not oracle['valid'] or oracle['cache'].get('verified_hits',0)==0 or oracle['cache'].get('mismatches'):
            raise RuntimeError('Live oracle failed or lacked cache-hit coverage')
        s['live_oracle']=oracle;persist()
        for repeat in range(3):
            for index,position in enumerate(('early','late')):
                order=['control','rowscache'] if (repeat+index)%2==0 else ['rowscache','control']
                entry=pair(f'{position}-r{repeat+1}',position,18001+repeat*100+index*10,plan['turns'][position],order)
                s['pairs'].append(entry);s['assessment']=assess(s['pairs']);persist()
                if not entry['result']['valid']:raise RuntimeError('Incomplete/invalid matched pair; retained for review')
        s['assessment']=assess(s['pairs']);s['holdout_pairs']=[];persist()
        if s['assessment']['passed_practical_gate']:
            for index,holdout in enumerate(plan['holdouts']):
                order=['rowscache','control'] if index==0 else ['control','rowscache']
                entry=pair(f'holdout-{index+1}','early',19001+index*10,holdout['turns'],order,Path(holdout['save']))
                s['holdout_pairs'].append(entry);persist()
                if not entry['result']['valid']:raise RuntimeError('Holdout pair incomplete; retained for review')
        s.update(phase='finished',finished=datetime.now(timezone.utc).isoformat(),
                 validated=bool(s['assessment']['passed_practical_gate'] and len(s['holdout_pairs'])==2
                                and all(p['result']['valid'] and p['result']['reduction']>0 for p in s['holdout_pairs'])))
        persist()
    except BaseException as exc:
        s.update(phase='needs_attention',error=repr(exc));persist();raise
    finally:batch.set_awake(False)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--control',type=Path);ap.add_argument('--checks',type=Path);args=ap.parse_args()
    if args.checks:checks(args.checks)
    elif args.control:control(args.control)
    else:launch()
