"""Frozen local six-profile tournament with a hard deadline and honest ranking."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import statistics
import random
import subprocess
import sys
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import batch
import bot_profiles
import paired_comparison as paired
from launch_attacking_12hour import free_commit
from tools.gameplay_scorecard import episode, VERSION

PROFILES = tuple(p for p in bot_profiles.NAMES if p != 'berzerker')
ENVIRONMENT = dict(CIV_ATTACK_ON_ARRIVAL='1', CIV_ESCORT_COORDINATION='1',
    CIV_PRODUCTION_REFLECTION='1', CIV_CAPITAL_GROWTH='0', CIV_CAMPAIGN_TRACE='0',
    OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', NUMEXPR_NUM_THREADS='1')


def schedule(profiles=PROFILES, maps=4):
    jobs = [dict(id='pilot-'+p, phase='pilot', profile=p, map=1, horizon=10, seed=47001)
            for p in ('standard', 'surprise-attack')]
    for m in range(1, maps+1):
        shift=(m-1)%len(profiles)
        order=profiles[shift:]+profiles[:shift]
        for p in order:
            jobs.append(dict(id=f'map-{m:02d}-{p}', phase='main', profile=p,
                             map=m, horizon=150, seed=47000+m))
    return jobs


def rank(rows, profiles=PROFILES, expected_maps=4):
    main=[r for r in rows if r['phase']=='main']
    common=[]
    for m in sorted({r['map'] for r in main}):
        group=[r for r in main if r['map']==m]
        if (len(group)==len(profiles) and {r['profile'] for r in group}==set(profiles)
                and all(r.get('score',{}).get('valid') for r in group)
                and all(r.get('fingerprint') for r in group)
                and len({r['fingerprint'] for r in group})==1):
            common.append(m)
    table=[]
    for p in profiles:
        good=[r for r in main if r['profile']==p and r['map'] in common]
        table.append(dict(profile=p, maps=len(good),
            mean_city_turns=statistics.mean(r['score']['city_turns'] for r in good) if good else None,
            survived=sum(r['score']['survived_horizon'] for r in good),
            completed=sum(r.get('score',{}).get('valid',False) for r in main if r['profile']==p)))
    table.sort(key=lambda r:-(r['mean_city_turns'] if r['mean_city_turns'] is not None else -1))
    for row in table:
        row['rank']=1+sum(r['mean_city_turns']>row['mean_city_turns'] for r in table) if common else None
    return dict(common_maps=common, ranking=table, provisional=len(common)<expected_maps,
        metric=VERSION, limits='Rank uses mean city-turns only on identical starts completed validly by every profile. '
        'Ties share rank. Survival, population, technology, disorder and captures are separate evidence. '
        'Missing/technical games are censored, never defeats. Ranking measures 150-turn city holding, not full-game victory.')


def run_job(folder, job_id):
    plan=paired.read(folder/'plan.json');job=next(j for j in plan['jobs'] if j['id']==job_id)
    output=folder/'jobs'/job_id
    if output.exists():raise RuntimeError('Existing attempt must not be overwritten')
    assets=folder/'assets';game=output/'game'
    paired.copy_game_assets(assets/'game',game)
    start=plan['starts'][job['map']-1]
    for ext,key in (('SVE','save_sha256'),('MAP','map_sha256')):
        source=folder/'starts'/f"map-{job['map']:02d}"/('CIVIL0.'+ext)
        if paired.digest(source)!=start[key]:raise RuntimeError('Frozen start changed')
        shutil.copyfile(source,game/source.name)
    glyph=output/'appdata/CivAutoPlayer/glyphs.json';glyph.parent.mkdir(parents=True)
    shutil.copyfile(assets/'glyphs.json',glyph)
    context=dict(experiment_id=plan['id'],job_id=job_id,start_id=f"map-{job['map']:02d}",
        replica=job['profile'],kind='ab_profile',profile=job['profile'],variant='control',rule=None,
        repeat=1,city_roads='early',slot=0,game_dir=str(game),appdata=str(output/'appdata'),
        bot_seed=job['seed'],**{k:plan[k] for k in ('bot_sha256','glyphs_sha256','game_assets_sha256',
        'dosbox_sha256','base_config_sha256')},**{k:start[k] for k in ('save_sha256','map_sha256')})
    paired.write(output/'context.json',context)
    args=SimpleNamespace(bot=assets/'Civ Auto Player.exe',dosbox=assets/'dosbox/DOSBox.exe',
        base_config=assets/'dosbox-base.conf',game_dir=game,stop=folder/'STOP',
        comparison_context=output/'context.json',turns=job['horizon'],seed=job['seed']-1,
        bot_environment=dict(plan['environment'],LOCALAPPDATA=str(output/'appdata')),
        difficulty='prince',brain=None,brain_cpu=False,bot_profile=job['profile'],split='eval',
        production_memory=None,background_window=True,batch_deadline=plan['deadline'],
        max_seconds=1200 if job['phase']=='pilot' else 5400,stall_seconds=300)
    result=batch.run_attempt(args,output/'attempt',1)
    paired.write(output/'result.json',result)


def report(folder, plan, state):
    rows=[]
    for job in plan['jobs']:
        output=folder/'jobs'/job['id'];result_path=output/'result.json'
        row=dict(job, status='pending')
        if result_path.exists():
            result=paired.read(result_path);row.update(status='finished',result=result)
            episodes=list(output.glob('attempt/episodes/*/summary.json'))
            if len(episodes)==1:
                ep=episodes[0].parent;row['score']=episode(ep,job['horizon'])
                events=[json.loads(x) for x in (ep/'events.jsonl').read_text().splitlines()]
                verified=[e for e in events if e['type']=='comparison_start_verified']
                row['fingerprint']=verified[0].get('state_sha256') if len(verified)==1 else None
                if result['outcome'] not in ('horizon','defeat'):
                    row['score'].update(valid=False,city_turns=None)
                    row['score']['issues'].append('runner_forced_or_technical_ending')
                observations=[e['observation'] for e in events if e['type']=='observation']
                def first(predicate):
                    return next((o['clock']['elapsed_turns'] for o in observations if predicate(o)),None)
                row['milestones']=dict(capital=first(lambda o:bool(o.get('cities'))),
                    monarchy_known=first(lambda o:'Monarchy' in o.get('techs',[])),
                    gunpowder_known=first(lambda o:'Gunpowder' in o.get('techs',[])),
                    monarchy_adopted=first(lambda o:o.get('government')=='Monarchy'))
        elif job['id'] in state.get('active',[]):row['status']='running'
        rows.append(row)
    value=dict(phase=state['phase'],updated=datetime.now(timezone.utc).isoformat(),jobs=rows,**rank(rows, expected_maps=len(plan['starts'])))
    paired.write(folder/'report.json',value)
    with (folder/'games.csv').open('w',newline='',encoding='utf-8') as stream:
        columns=['id','profile','map','phase','status','turns','ending','valid','city_turns','survived_horizon']
        writer=csv.DictWriter(stream,fieldnames=columns);writer.writeheader()
        for row in rows:
            score=row.get('score',{});result=row.get('result',{})
            writer.writerow({**{k:row[k] for k in columns[:5]},'turns':result.get('completed_turns'),
                'ending':result.get('reason'),**{k:score.get(k) for k in columns[7:]}})
    paired.write(folder/'paired-vs-standard.json',paired_effects(rows,value['common_maps']))
    lines=['# Profile tournament', '', f"Status: {state['phase']}. Deadline: {plan['expected_stop_local']}.",
           f"Completed common maps: {len(value['common_maps'])}/{len(plan['starts'])}. Ranking is incomplete until all planned maps are valid.",
           '', '| Profile | Rank | Comparable maps | Mean city-turns | Survived | Valid games |',
           '|---|---:|---:|---:|---:|---:|']
    for r in value['ranking']:
        lines.append(f"| {r['profile']} | {r['rank']} | {r['maps']} | {r['mean_city_turns']} | {r['survived']} | {r['completed']} |")
    lines+=['', '| Attempt | Status | Turns | Ending |','|---|---|---:|---|']
    for r in rows:
        result=r.get('result',{});progress=batch.read_json(folder/'jobs'/r['id']/'attempt/status.json')
        lines.append(f"| {r['id']} | {r['status']} | {result.get('completed_turns',progress.get('turns',''))} | {result.get('reason','')} |")
    lines+=['',value['limits'],'','Detailed checkpoints, milestones, ownership evidence and all excluded attempts: report.json.',
            'Stop this tournament with Stop Profile Tournament.ps1 in the project folder.']
    (folder/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    return rows


def paired_effects(rows, common_maps):
    """Descriptive paired bootstrap; maps, not individual turns, are resampled."""
    lookup={(r['map'],r['profile']):r['score']['city_turns'] for r in rows
            if r['phase']=='main' and r['map'] in common_maps}
    effects=[]
    for profile in PROFILES:
        if profile=='standard':continue
        differences=[lookup[m,profile]-lookup[m,'standard'] for m in common_maps]
        item=dict(profile=profile,maps=len(differences),differences=differences,
                  mean_difference=statistics.mean(differences) if differences else None,
                  wins=sum(d>0 for d in differences),ties=sum(d==0 for d in differences),
                  losses=sum(d<0 for d in differences),bootstrap_95_interval=None)
        if len(differences)>=2:
            rng=random.Random(73129)
            samples=sorted(statistics.mean(rng.choices(differences,k=len(differences))) for _ in range(2000))
            item['bootstrap_95_interval']=[samples[49],samples[1949]]
        effects.append(item)
    return dict(comparisons=effects,method='Paired map bootstrap, 2000 resamples, fixed seed; difference in city-turns versus Standard. '
        'Exploratory 95% percentile intervals, not adjusted for multiple comparisons. Only common valid maps included; '
        'technical exclusions may bias results. Interim results are descriptive; assess the frozen 30-map batch at completion.')


def control(folder):
    plan=paired.read(folder/'plan.json');state=dict(phase='pilot',pid=os.getpid(),active=[])
    # A source or asset edit must never silently change this overnight experiment.
    for relative,digest in plan['frozen_sha256'].items():
        if paired.digest(folder/relative)!=digest:raise RuntimeError('Frozen input changed: '+relative)
    active={};pending=[j for j in plan['jobs'] if not j.get('reused_from')];done=[];last_report=0;stopping_at=None
    def persist():paired.write(folder/'session.json',dict(state,output=str(folder),expected_stop=plan['expected_stop']))
    batch.set_awake(True)
    try:
        while pending or active:
            if (folder/'STOP').exists():state['stop_reason']='user_stop'
            elif time.time()>=plan['deadline']:state['stop_reason']='time_limit'
            elif free_commit()<512*1024**2 or shutil.disk_usage(folder).free<2*1024**3:state['stop_reason']='resource_reserve'
            if state.get('stop_reason'):
                (folder/'STOP').touch();pending=[]
                if stopping_at is None:stopping_at=time.monotonic()
                if time.monotonic()-stopping_at>60:
                    for process,_ in active.values():
                        if process.poll() is None:
                            subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'],capture_output=True)
            for job_id,(process,log) in list(active.items()):
                if process.poll() is not None:
                    log.close();done.append(job_id);del active[job_id]
                    if not (folder/'jobs'/job_id/'result.json').exists():
                        paired.write(folder/'jobs'/job_id/'result.json',dict(outcome='technical_failure',reason='worker_exit',exit_code=process.returncode))
            if state['phase']=='pilot' and len(done)==2 and not active:
                rows=report(folder,plan,state)
                pilots=[r for r in rows if r['phase']=='pilot']
                if not (all(r.get('score',{}).get('valid') and r['result']['reason']=='turn_limit' for r in pilots)
                        and pilots[0].get('fingerprint') and pilots[0]['fingerprint']==pilots[1].get('fingerprint')):
                    state['stop_reason']='pilot_failed';pending=[]
                else:state['phase']='running'
            while pending and len(active)<2 and not state.get('stop_reason'):
                if state['phase']=='pilot' and pending[0]['phase']!='pilot':break
                job=pending.pop(0)
                log=(folder/(job['id']+'-runner.log')).open('w')
                cmd=[sys.executable,str(folder/'controller/tools/run_profile_tournament.py'),'--job',job['id'],'--folder',str(folder)]
                try:process=subprocess.Popen(cmd,cwd=folder/'controller',stdout=log,stderr=subprocess.STDOUT,
                    env=dict(os.environ,**plan['environment']),creationflags=subprocess.CREATE_NO_WINDOW)
                except BaseException:log.close();raise
                active[job['id']]=(process,log)
            state['active']=list(active);persist()
            if time.time()-last_report>20:report(folder,plan,state);last_report=time.time()
            if not active and (not pending or state.get('stop_reason')):break
            time.sleep(2)
        state['phase']='finished';state.setdefault('stop_reason','queue_complete')
    except BaseException as exc:
        state.update(phase='needs_attention',error=repr(exc));raise
    finally:
        (folder/'STOP').touch()
        for process,log in active.values():
            try:process.wait(timeout=45)
            except subprocess.TimeoutExpired:
                subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'],capture_output=True)
            log.close()
        state['active']=[];state['finished']=datetime.now(timezone.utc).isoformat()
        persist();report(folder,plan,state);batch.set_awake(False)


def launch(hours=10, maps=4):
    if not 0<hours<=60:raise ValueError('Choose up to sixty hours')
    if not 1<=maps<=30:raise ValueError('Choose 1 to 30 maps')
    latest=ROOT/'build/profile-tournament-latest.json'
    if latest.exists():
        previous=Path(paired.read(latest)['output'])/'session.json'
        if not previous.exists() or paired.read(previous)['phase'] not in ('finished','needs_attention'):
            raise RuntimeError('Review the existing tournament before starting another')
    if free_commit()<3*1024**3 or shutil.disk_usage(ROOT).free<4*1024**3:raise RuntimeError('Insufficient resources')
    from tools.run_quick_selection_comparison import audit
    binary=ROOT/'dist-berzerker/Civ Auto Player.exe'
    checks=audit(binary,'berzerker-retry-focused-fixed.log',('berzerker','bot_profiles','surprise_attack'))
    package=Path(paired.read(ROOT/'build/worker-package-latest.json')['folder'])
    manifest=paired.read(package/'package-manifest.json')
    for name,digest in manifest['sha256'].items():
        if paired.digest(package/name)!=digest:raise RuntimeError('Package changed: '+name)
    starts=paired.read(ROOT/'build/pre-founding-starts-latest.json')['starts']
    if len(starts)!=maps or len({s['map_sha256'] for s in starts})!=maps:raise RuntimeError('Need the requested number of distinct starts')
    used={s['map_sha256'] for path in (ROOT/'comparisons').glob('profile-tournament-*/plan.json')
          for s in paired.read(path).get('starts',[])}
    if any(s['map_sha256'] in used for s in starts):raise RuntimeError('Tournament requires new maps')
    for s in starts:
        if s['cities']!=0 or s['native_turn'] not in (0,1):raise RuntimeError('Need pre-founding starts')
        if paired.digest(s['save'])!=s['save_sha256'] or paired.digest(Path(s['save']).with_suffix('.MAP'))!=s['map_sha256']:
            raise RuntimeError('Start changed')
    now=datetime.now(timezone.utc);folder=ROOT/'comparisons'/('profile-tournament-'+now.strftime('%Y%m%dT%H%M%SZ'))
    folder.mkdir();assets=folder/'assets';assets.mkdir();controller=folder/'controller';controller.mkdir()
    for path in ROOT.glob('*.py'):shutil.copy2(path,controller/path.name)
    shutil.copytree(ROOT/'tools',controller/'tools',ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copyfile(binary,assets/'Civ Auto Player.exe');shutil.copytree(package/'dosbox',assets/'dosbox')
    paired.copy_game_assets(package/'game',assets/'game')
    shutil.copyfile(package/'dosbox-base.conf',assets/'dosbox-base.conf')
    shutil.copyfile(package/'comparison-glyphs.json',assets/'glyphs.json')
    for i,s in enumerate(starts,1):
        target=folder/'starts'/f'map-{i:02d}';target.mkdir(parents=True)
        for ext in ('.SVE','.MAP'):shutil.copyfile(Path(s['save']).with_suffix(ext),target/('CIVIL0'+ext))
    deadline=time.time()+hours*3600
    plan=dict(id=folder.name,profiles=PROFILES,workers=2,hours=hours,deadline=deadline,
        expected_stop=datetime.fromtimestamp(deadline,timezone.utc).isoformat(),
        expected_stop_local=datetime.fromtimestamp(deadline).astimezone().isoformat(),
        jobs=schedule(maps=maps),starts=starts,environment=ENVIRONMENT,audit=checks,
        bot_sha256=paired.digest(binary),glyphs_sha256=paired.digest(assets/'glyphs.json'),
        dosbox_sha256=paired.digest(assets/'dosbox/DOSBox.exe'),base_config_sha256=paired.digest(assets/'dosbox-base.conf'),
        game_assets_sha256=hashlib.sha256(json.dumps(paired.game_hashes(assets/'game'),sort_keys=True).encode()).hexdigest(),
        frozen_sha256={str(p.relative_to(folder)):paired.digest(p) for base in (controller,assets,folder/'starts') for p in base.rglob('*') if p.is_file()},
        protocol=f'Two ten-turn pilots on the same pre-founding map, then {maps*len(PROFILES)} games: six profiles x {maps} maps, '
        '150 elapsed native turns or confirmed defeat. Identical build, assets, glyphs and seeds per map. '
        'Two workers; rotated profile order; no retries. 90-minute per-game and five-minute no-progress caps. '
        f'{hours}-hour total cap includes pilots. Rank only maps valid for all active profiles, by mean city-turns. '
        'Detailed survival/population/technology/disorder/capture results retained; technical failures censored. '
        'No training, uploads, policy changes or automatic promotion. Stop may leave unplayed jobs.')
    paired.write(folder/'plan.json',plan);(folder/'TELEMETRY_LOCAL_ONLY').write_text('Local evaluation only.\n')
    paired.write(folder/'session.json',dict(phase='starting',output=str(folder)))
    report(folder,plan,dict(phase='starting',active=[]))
    with (folder/'controller.log').open('w') as log:
        proc=subprocess.Popen([sys.executable,str(controller/'tools/run_profile_tournament.py'),'--control','--folder',str(folder)],
            cwd=controller,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
    receipt=dict(output=str(folder),pid=proc.pid,expected_stop=plan['expected_stop'],expected_stop_local=plan['expected_stop_local'])
    paired.write(latest,receipt);print(json.dumps(receipt,indent=2))


if __name__=='__main__':
    raise SystemExit('Personality tournaments are retired. Use Start Autoplay.ps1 for the single baseline bot.')
