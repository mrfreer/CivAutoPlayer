"""Sequential, local first-pass screens for speed experiments 3 through 10.

These are labeled analytical screens, microbenchmarks and offline replays;
they are not substitutes for live matched-start validation.
"""
import ast,ctypes,hashlib,json,re,statistics,subprocess,sys,time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import production
from speed_prototypes import PanelCache,InspectionBudget,staged_plan


OUT=ROOT/'build/speed-first-pass-20261030'


def write(name,value):
    OUT.mkdir(exist_ok=True)
    (OUT/name).write_text(json.dumps(value,indent=2),encoding='utf-8')


def measured(fn):
    start=time.perf_counter();value=fn();return time.perf_counter()-start,value


def main():
    assert all(json.loads((ROOT/f'build/enemy-cycles-{a}-early-latest.json').read_text()).get('passed') for a in ('control','boost'))
    OUT.mkdir(exist_ok=True)
    results={}
    def finish(n,result):
        results[str(n)]=result;write('results.json',results)
        print('Experiment',n,json.dumps(result)[:1200],flush=True)
    baseline=json.loads((ROOT/'build/timing-baseline-late-latest.json').read_text())
    play=baseline['timing']['phases']['play'];play_total=sum(play.values())
    case=json.loads((ROOT/'build/caesarea-production-replay-20261028.json').read_text())
    context=case['recorded_context'];options=case['event']['options']

    # 3: actual pure planner calls versus executor dispatch, not synthetic work.
    count=1000
    direct,answers=measured(lambda:[production.choose_by_rules(options,dict(context)) for _ in range(count)])
    with ThreadPoolExecutor(max_workers=1) as pool:
        threaded,other=measured(lambda:list(pool.map(lambda _:production.choose_by_rules(options,dict(context)),range(count))))
    assert answers==other
    finish(3,dict(kind='planner_dispatch_microbenchmark',calls=count,direct_seconds=direct,threaded_seconds=threaded,
                  decisions_equal=True,maximum_profile_fraction_available=play['planning']/play_total,
                  decision='Do not prototype live pipelining yet: planning is a tiny measured fraction; executor dispatch adds cost.',
                  limits='Recorded production planning only. Does not test background military planning or its freshness checks.'))

    # 4: Amdahl ceiling is itself a measured screening criterion. Do not invent
    # a memory-parser speedup from a fake raw snapshot.
    fraction=play['memory']/play_total
    finish(4,dict(kind='profile_upper_bound_screen',memory_seconds=play['memory'],play_seconds=play_total,
                  maximum_wall_time_fraction_saved=fraction,ideal_speedup_if_decoding_were_free=1/(1-fraction),
                  decision='Defer task-specific decoder prototype: even eliminating all measured decoding saves under 1% on this sample.',
                  limits='Workload-specific two-turn sample; rerun on longer games before generalizing. No decoder implementation was benchmarked.'))

    # Shared immutable screenshot corpus. OCR learning files stay private.
    from PIL import Image
    import civbot,ocr
    package=Path(json.loads((ROOT/'build/roster-followthrough-candidate.json').read_text())['folder'])
    base_glyphs=json.loads((package/'comparison-glyphs.json').read_text())
    ocr.DATA_DIR=str(OUT);ocr.GLYPH_FILE=str(OUT/'glyphs.json');ocr.UNKNOWN_FILE=str(OUT/'unknown.json')
    ocr._glyphs=dict(base_glyphs);ocr._unknown={}
    frames=[];names=[]
    for path in sorted((ROOT/'tests/fixtures').glob('*.png')):
        with Image.open(path) as image:
            if image.size!=(320,200):continue
            frame=civbot.Frame(image.convert('RGB'))
        if frame.is_map_view():frames.append(frame);names.append(path.name)
    assert frames
    frozen=dict(ocr._glyphs)
    workload=frames*6
    def panel_work(cached):
        ocr._glyphs=dict(frozen);ocr._unknown={};cache=PanelCache();values=[]
        for frame in workload:
            values.append(cache.read(frame,civbot.Frame.panel_lines,ocr._glyphs) if cached else frame.panel_lines())
        return values,dict(ocr._glyphs),dict(ocr._unknown),cache.hits,cache.misses
    plain,old=measured(lambda:panel_work(False));cached,new=measured(lambda:panel_work(True))
    assert old[:3]==new[:3], 'OCR text or learning side effects changed'
    finish(5,dict(kind='exact_panel_cache_microbenchmark',frames=len(frames),reads=len(workload),
                  plain_seconds=plain,cached_seconds=cached,ratio=cached/plain,hits=new[3],misses=new[4],
                  text_and_learning_equal=True,corpus=names,
                  decision='Eligible for live matched-start trial only if faster; not enabled in production.',
                  limits='Repeated saved panels favor cache reuse. Does not establish live hit rate or total game speed.'))

    # 6: replay recorded refresh arrivals through a bounded proposal. Urgency
    # was not logged, so report both optimistic routine and all-urgent bounds.
    session=json.loads((ROOT/'build/desktop-12hour-session.json').read_text());batch=Path(session['output'])
    streams=list(batch.glob('worker-*/trials/attempt-*/episodes/*/events.jsonl'))
    request_sets=[]
    for stream in streams:
        requests=[]
        for line in stream.open(encoding='utf-8'):
            try:e=json.loads(line)
            except ValueError:continue
            if e['type']=='city_roster_refresh_requested':requests.append(e)
        if requests:request_sets.append(requests)
    bounds=[]
    for urgent in (False,True):
        served=0;delays=[];arrivals=0
        for events in request_sets:
            q=InspectionBudget(1,3);by_turn={}
            for e in events:by_turn.setdefault(e['native_turn'],[]).append(e)
            for tick in range(min(by_turn),max(by_turn)+4):
                for e in by_turn.get(tick,[]):q.add(e['city'],tick,urgent);arrivals+=1
                for city,start,_ in q.take(tick):served+=1;delays.append(tick-start)
            assert not q.pending
        bounds.append(dict(all_urgent=urgent,requests=arrivals,simulated_visits=served,
                           maximum_delay=max(delays,default=0),mean_delay=statistics.mean(delays) if delays else 0))
    finish(6,dict(kind='inspection_arrival_replay',bounds=bounds,
                  decision='Do not enable a blanket visit budget: request records lack urgency labels; classify emergencies before a live comparison.',
                  limits='Counterfactual scheduling only. A simulated visit is not a verified UI refresh and does not prove a city remained safe.'))

    # 7: change only this benchmark process's affinity, always restore it.
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.GetCurrentProcess.restype=ctypes.c_void_p
    kernel.GetProcessAffinityMask.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_size_t),ctypes.POINTER(ctypes.c_size_t)]
    kernel.SetProcessAffinityMask.argtypes=[ctypes.c_void_p,ctypes.c_size_t]
    handle=kernel.GetCurrentProcess();original=ctypes.c_size_t();system=ctypes.c_size_t()
    if not kernel.GetProcessAffinityMask(handle,ctypes.byref(original),ctypes.byref(system)):raise ctypes.WinError(ctypes.get_last_error())
    single=original.value & -original.value;affinity=[]
    try:
        for mode,mask in [('default',original.value),('single',single),('single',single),('default',original.value)]:
            if not kernel.SetProcessAffinityMask(handle,mask):raise ctypes.WinError(ctypes.get_last_error())
            seconds,answer=measured(lambda:panel_work(False))
            assert answer[:3]==old[:3]
            affinity.append(dict(mode=mode,seconds=seconds,mask=mask))
    finally:
        if not kernel.SetProcessAffinityMask(handle,original.value):raise ctypes.WinError(ctypes.get_last_error())
    finish(7,dict(kind='counterbalanced_ocr_affinity_microbenchmark',runs=affinity,restored_mask=original.value,
                  decision='Keep normal scheduling pending a full multi-worker comparison.',
                  limits='One OCR process on logical CPUs; no emulator or aggregate worker throughput was tested.'))

    # 8: executable labeled controller obstacle course, using existing failures.
    suites=[('worker_notice','test_worker_notice'),('roster_followthrough','test_roster_followthrough'),
            ('campaign','test_campaign'),('project_safety','test_projects')]
    course=[]
    for name,module in suites:
        path=OUT/(name+'.log');start=time.perf_counter()
        with path.open('w') as log:run=subprocess.run([sys.executable,'-m','unittest',module],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
        course.append(dict(scenario=name,module=module,seconds=time.perf_counter()-start,passed=run.returncode==0,log=str(path)))
        if run.returncode:raise RuntimeError('Obstacle course failed: '+name)
    finish(8,dict(kind='offline_controller_obstacle_course',cases=course,
                  live_companions=[json.loads((ROOT/f'build/timing-baseline-{p}-latest.json').read_text())['output'] for p in ('early','late')],
                  decision='Use this short suite for screening before live runs.',
                  limits='Controller tests plus two retained saved-game baselines; not a live replay of every historical combat loss.'))

    # 9: exact same-second city contexts, never invent missing context.
    cases=[];skipped=0
    for stream in streams:
        logpath=stream.parents[2]/'bot.log'
        if not logpath.exists():continue
        contexts={}
        for line in logpath.read_text(errors='replace').splitlines():
            m=re.match(r'(\d\d:\d\d:\d\d)\s+(.+?): (\{.*\})$',line)
            if m:
                try:contexts[(m[1],m[2])]=ast.literal_eval(m[3])
                except (ValueError,SyntaxError):pass
        for line in stream.open(encoding='utf-8'):
            try:e=json.loads(line)
            except ValueError:continue
            if e['type']!='decision' or e.get('kind')!='production' or e.get('trace',{}).get('source')!='rules':continue
            # All source records here are October Eastern daylight time.
            local=(datetime.fromisoformat(e['time'])-timedelta(hours=4)).strftime('%H:%M:%S')
            context=contexts.get((local,e['city']))
            if context is None:skipped+=1;continue
            cases.append(dict(run=stream.parent.name,decision_id=e['decision_id'],context=context,
                              options=e['options'],recorded=e['trace'].get('rules_pick',e['selected_action'])))
    assert cases,'No exact decision contexts found'
    elapsed,picks=measured(lambda:[production.choose_by_rules(c['options'],c['context']) for c in cases])
    differences=[dict(run=c['run'],decision_id=c['decision_id'],recorded=c['recorded'],replayed=p)
                 for c,p in zip(cases,picks) if c['recorded']!=p]
    write('decision-corpus.json',cases)
    finish(9,dict(kind='recorded_production_replay',cases=len(cases),skipped_missing_context=skipped,
                  planner_seconds=elapsed,decisions_per_second=len(cases)/elapsed,differences=differences,
                  decision='Use retained exact-context corpus for rapid planner regression checks.',
                  limits='Own recorded contexts; no movement, UI or combat validation. Missing contexts are skipped rather than guessed.'))

    # 10: executable pre-registration, not a fictitious retrospective win rate.
    plan=staged_plan(['unchanged','exact_panel_cache'],['early-screen'],['late-validation'],['fresh-holdout-01','fresh-holdout-02'])
    old=Path(json.loads((ROOT/'build/viewport-selection-comparison-latest.json').read_text())['output'])
    positions={'screen':[old/'position-01/starts/start-01'],
               'medium':[old/'position-02/starts/start-01'],
               'final':[ROOT/'build/paired-aa-isolated-20261019/starts/start-02',ROOT/'build/paired-aa-isolated-20261019/starts/start-03']}
    frozen={}
    for stage,folders in positions.items():
        frozen[stage]=[]
        for folder in folders:
            save=folder/'CIVIL0.SVE';mapfile=folder/'CIVIL0.MAP'
            assert save.stat().st_size==37856 and mapfile.stat().st_size>0
            frozen[stage].append(dict(folder=str(folder),save_sha256=hashlib.sha256(save.read_bytes()).hexdigest(),
                                      map_sha256=hashlib.sha256(mapfile.read_bytes()).hexdigest()))
    identities=[{(p['save_sha256'],p['map_sha256']) for p in frozen[s]} for s in ('screen','medium','final')]
    assert not any(identities[i]&identities[j] for i in range(3) for j in range(i))
    plan.update(frozen_positions=frozen,
                holdout_definition='Archived positions held out from this speed-candidate evaluation, not newly generated or historically unused worlds.',
                execution_gate='Do not advance slower or unsafe candidates merely to fill the schedule; no final trial has run.')
    write('staged-budget-plan.json',plan)
    finish(10,dict(kind='staged_budget_protocol',plan_file=str(OUT/'staged-budget-plan.json'),
                   decision='Protocol prepared; do not claim a compute saving until prospectively executed.',
                   limits='Stage allocation and sample-isolation checks only; no long final trial has run.'))


if __name__=='__main__':main()
