"""Frozen, isolated saved-position A/A evaluation jobs."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
from types import SimpleNamespace
import time
import uuid

def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))
def write(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_suffix('.tmp');temporary.write_text(json.dumps(value,indent=2),encoding='utf-8');temporary.replace(path)

def prepare(output,saves,turns=10,profile_a='balanced',profile_b='balanced',variant_b='control',repeats=1):
    output=Path(output)
    if output.exists():raise ValueError('Use a new experiment directory')
    if turns<1 or len(saves)<1:raise ValueError('Need saves and a positive horizon')
    from expansion_trial import VARIANTS
    if variant_b not in VARIANTS or not 1 <= repeats <= 10:raise ValueError('Invalid rule variant or repeats')
    if variant_b != 'control' and profile_a != profile_b:raise ValueError('Rule trials require identical profiles')
    profiles={'A':profile_a,'B':profile_b}
    if any(p not in ('standard','army-aggressive','builder','balanced','science','surprise-attack') for p in profiles.values()):raise ValueError('Unknown comparison profile')
    # Validate everything before creating a partially prepared experiment.
    seen=set();positions=[]
    for source in map(Path,saves):
        companion=source.with_suffix('.MAP')
        if source.stat().st_size!=37856 or not companion.is_file() or companion.stat().st_size==0:
            raise ValueError('Each position needs a 37856-byte SVE and its MAP companion')
        identity=(digest(source),digest(companion))
        if identity in seen:raise ValueError('Duplicate starting positions')
        seen.add(identity);positions.append((source,companion,identity))
    plan=dict(schema_version=1,experiment_id='paired-'+uuid.uuid4().hex[:12],kind='ab_rule' if variant_b!='control' else 'aa_smoke' if profile_a==profile_b else 'ab_profile',turns=turns,profiles=profiles,
              variants={'A':'control','B':variant_b},rule=variant_b if variant_b!='control' else None,repeats=repeats,
              profile='balanced',split='eval',created_at=time.time(),starts=[],jobs=[])
    for index,(source,companion,identity) in enumerate(positions,1):
        name=f'start-{index:02d}';folder=output/'starts'/name;folder.mkdir(parents=True)
        shutil.copyfile(source,folder/'CIVIL0.SVE');shutil.copyfile(companion,folder/'CIVIL0.MAP')
        plan['starts'].append(dict(start_id=name,save_sha256=identity[0],map_sha256=identity[1]))
        # Counterbalance which replica runs first, instead of always favoring A.
        for repeat in range(1,repeats+1):
            for replica in ('AB' if (index+repeat)%2==0 else 'BA'):
                suffix='' if repeats==1 else f'-r{repeat:02d}'
                plan['jobs'].append(dict(job_id=name+suffix+'-'+replica,start_id=name,replica=replica,
                    repeat=repeat,seed=9000+index+1000*(repeat-1),profile=profiles[replica],
                    variant=plan['variants'][replica],city_roads='off' if variant_b=='early_city_roads' and replica=='A' else 'early'))
    write(output/'plan.json',plan)
    return plan

def game_hashes(game):
    return {str(p.relative_to(game)).replace('\\','/'):digest(p) for p in sorted(game.rglob('*'))
            if p.is_file() and p.suffix.upper() not in ('.SVE','.MAP') and p.name.upper()!='CHKLIST.CPS'}


def copy_game_assets(source,destination):
    shutil.copytree(source,destination,ignore=shutil.ignore_patterns('*.SVE','*.MAP','save_backup','CHKLIST.CPS'))

def validate_context(context,bot):
    if context.get('slot')!=0:raise ValueError('Only isolated slot zero is supported')
    game=Path(context['game_dir'])
    if digest(game/'CIVIL0.SVE')!=context['save_sha256'] or digest(game/'CIVIL0.MAP')!=context['map_sha256']:
        raise ValueError('Saved position does not match the frozen plan')
    if digest(bot)!=context['bot_sha256']:raise ValueError('Bot executable changed')
    if 'glyphs_sha256' in context and digest(Path(context['appdata'])/'CivAutoPlayer/glyphs.json')!=context['glyphs_sha256']:
        raise ValueError('Initial OCR state changed')

def initial_fingerprint(snapshot):
    fields=('civ_names','treasury','advances','government','city_counts','unit_counts','year','turn_counter','cities','units','visibility')
    values={name:snapshot.field(name).hex() for name in fields}
    return hashlib.sha256(json.dumps(values,sort_keys=True).encode()).hexdigest()

def slot_zero_selected(frame):
    """Require the one occupied save and nine empty slots, with row zero selected."""
    import menus
    rows=[(y,text.strip().rstrip(' ?')) for y,_,text in menus.rows(frame)
          if text.strip().rstrip(' ?')=='(EMPTY)' or re.search(r'/\d+ (BC|AD)$',text.strip())]
    if len(rows)!=10 or rows[0][1]=='(EMPTY)' or any(text!='(EMPTY)' for _,text in rows[1:]):return False
    y=rows[0][0]
    if any(yy!=y+8*i for i,(yy,_) in enumerate(rows)):return False
    fill=frame.px[52,y+1];page=frame.px[52,y+9]
    return fill!=page and fill!=(0,0,0) and sum(frame.px[x,yy]==fill for x in range(52,240) for yy in range(y,y+8))>700

def saved_civilization(frame):
    if not slot_zero_selected(frame):return None
    import menus
    for _,_,text in menus.rows(frame):
        match=re.search(r", ([A-Za-z][A-Za-z .'-]*)/\d+ (BC|AD)$",text.strip())
        if match:return match.group(1)
    return None


def saved_title_screen(frame):
    """Exact title-art silhouette; an unknown screen never gets an intro key."""
    px=frame.px
    signature=hashlib.sha256(bytes(px[x,y][0]>50 and px[x,y][1]>30
        for y in range(75,140) for x in range(8,312))).hexdigest()
    return signature=='4a3fa779cbc7ad7680b3fb6fd4d3310a147b638bf19fcd8056d821434a055585'


def load_menu_selection(frame):
    """Recognize all five title-menu rows and its one selected fill."""
    import menus
    labels=('Start a New Game','Load a Saved Game','EARTH','Customize World','View Hall of Fame')
    rows=[(y,text.strip(' ?')) for y,_,text in menus.rows(frame) if text.strip(' ?') in labels]
    if tuple(text for _,text in rows)!=labels:return None
    if any(y!=rows[0][0]+8*i for i,(y,_) in enumerate(rows)):return None
    fills=[frame.px[105,y] for y,_ in rows]
    from collections import Counter
    common,count=Counter(fills).most_common(1)[0]
    selected=[i for i,color in enumerate(fills) if color!=common]
    if count!=4 or len(selected)!=1:return None
    return selected[0]

def freeze_glyphs(root,source):
    frozen=root/'frozen-glyphs.json'
    if not frozen.exists():
        if not source.is_file():raise ValueError('Need an existing OCR glyph template')
        contents=source.read_bytes()
        if not isinstance(json.loads(contents),dict):raise ValueError('Invalid OCR template')
        frozen.write_bytes(contents)
    return frozen

def summarize(root,plan):
    rows=[];pairs=[]
    for job in plan['jobs']:
        folder=root/'jobs'/job['job_id'];result=read(folder/'result.json') if (folder/'result.json').exists() else None
        evidence=[];checkpoints={};interventions=0;second_city_turn=None;road_assignments=0;road_status={};first_road_connection=None;road_completions=0;reinforcement_arrivals=[];budget_events=[]
        scout_events=[]
        for events in folder.glob('attempt/episodes/*/events.jsonl'):
            for line in events.read_text(encoding='utf-8').splitlines():
                try:
                    event=json.loads(line)
                    scout_events.append(event)
                    if event.get('type') in ('observation','research_budget_intervention','research_budget_result'):budget_events.append(event)
                    if event.get('type')=='comparison_start_verified':evidence.append(event)
                    if event.get('type')=='expansion_review':interventions+=1
                    if event.get('type')=='city_road_assignment':road_assignments+=1
                    if event.get('type')=='city_road_completed':road_completions+=1
                    if event.get('type')=='reinforcement_arrival' and event.get('reason')=='weak_city':reinforcement_arrivals.append(event['elapsed_turns'])
                    if event.get('type')=='observation' and event.get('periodic',True) and event.get('observation'):
                        turn=event.get('turn',0);metrics=event['observation'].get('metrics',{})
                        road_status=event['observation'].get('city_roads',{})
                        if road_status.get('connected_pairs',0)>0 and first_road_connection is None:first_road_connection=turn
                        if metrics.get('cities',0)>=2 and second_city_turn is None:second_city_turn=turn
                        for mark in (10,20,40,60,100,200,300):
                            if mark<=turn<=mark+2 and str(mark) not in checkpoints:
                                checkpoints[str(mark)]={'turn':turn,'metrics':metrics,'city_roads':road_status}

                except ValueError:pass
        import research_budget,scout_trial,monarchy_trial,village_trial,defense_trial,donor_safety
        rows.append(dict(**job,result=result,start_evidence=evidence,checkpoints=checkpoints,budget=research_budget.summarize(budget_events,plan['turns']),
                         budget_events=budget_events,scouting=scout_trial.summarize(scout_events),
                         monarchy=monarchy_trial.summarize(scout_events,plan['turns']) if plan.get('rule') in (monarchy_trial.VARIANT,monarchy_trial.DELAY_VARIANT) else None,
                         tribal_villages=village_trial.summarize(scout_events,plan['turns']) if plan.get('rule')=='nearby_tribal_villages' else None,
                         learned_defense=defense_trial.summarize(scout_events,plan['turns']) if plan.get('rule')==defense_trial.VARIANT else None,
                         donor_safety=donor_safety.summarize(scout_events,plan['turns']) if plan.get('rule')==donor_safety.VARIANT else None,
                         defense_outcomes=defense_trial.summarize(scout_events,plan['turns']) if plan.get('rule')==donor_safety.VARIANT else None,
                         expansion_reviews=interventions,second_city_turn=second_city_turn,road_assignments=road_assignments,
                         first_road_connection=first_road_connection,road_status=road_status,road_completions=road_completions,
                         reinforcement_arrivals=reinforcement_arrivals))
    for start,repeat in ((s,r) for s in plan['starts'] for r in range(1,plan.get('repeats',1)+1)):
        pair=[r for r in rows if r['start_id']==start['start_id'] and r.get('repeat',1)==repeat]
        completed=all(r['result'] is not None for r in pair)
        verified=completed and len(pair)==2 and all(len(r['start_evidence'])==1 for r in pair)
        matched=bool(verified and len({r['start_evidence'][0]['state_sha256'] for r in pair})==1)
        comparable=matched and all(r['result']['outcome'] in ('horizon','defeat') and
                                  r['result'].get('summary',{}).get('initial') is not None and
                                  r['result'].get('summary',{}).get('final') is not None for r in pair)
        if comparable and any(r['result']['summary'].get('turn_accounting')=='native_game_turn_counter_v1' for r in pair):
            comparable=all(r['result']['summary'].get('turn_accounting')=='native_game_turn_counter_v1'
                and (r['result']['outcome']=='defeat' or
                     (r['result']['summary'].get('horizon_exact') is True and
                      r['result']['summary'].get('final_observation_at_boundary') is True)) for r in pair)
        pairs.append(dict(start_id=start['start_id'],repeat=repeat,complete=completed,initial_states_match=matched,
                          comparable=comparable,replicas=[dict(replica=r['replica'],variant=r.get('variant','control'),profile=r.get('profile',plan['profile']),
                          city_roads=r.get('city_roads','off'),road_assignments=r['road_assignments'],
                          first_road_connection=r['first_road_connection'],road_status=r['road_status'],
                          road_completions=r['road_completions'],reinforcement_arrivals=r['reinforcement_arrivals'],
                          budget=r['budget'],scouting=r['scouting'],monarchy=r['monarchy'],
                          tribal_villages=r['tribal_villages'],
                          learned_defense=r['learned_defense'],
                          donor_safety=r['donor_safety'],defense_outcomes=r['defense_outcomes'],
                          checkpoints=r['checkpoints'],expansion_reviews=r['expansion_reviews'],second_city_turn=r['second_city_turn'],
                          outcome=r['result']['outcome'] if r['result'] else 'pending',
                          turn_accounting=r['result'].get('summary',{}).get('turn_accounting','legacy_screen_year_observations') if r['result'] else None,
                          game_clock=r['result'].get('summary',{}).get('game_clock') if r['result'] else None,
                          turns=r['result'].get('completed_turns') if r['result'] else None,
                          final=r['result'].get('summary',{}).get('final') if r['result'] else None) for r in pair]))
        if plan.get('rule')=='research_budget_recovery':
            common=min((r['result'].get('completed_turns',0) or 0 for r in pair if r['result']),default=0) if completed else 0
            common_rows={r['replica']:research_budget.summarize(r['budget_events'],common) for r in pair}
            covered=common>0 and all(r.get('last_observed_turn')==common for r in common_rows.values())
            a,b=common_rows.get('A',{}),common_rows.get('B',{})
            fields=('mean_science','science_zero_turns','technology_gain','gold_final','gold_min','disorder_turns','disorder_city_turns')
            pairs[-1]['budget_comparison']=dict(common_horizon=common,covered=covered,comparable=bool(comparable and covered),
                metrics=common_rows,delta_B_minus_A={k:b[k]-a[k] for k in fields if covered and k in a and k in b})
    report=dict(experiment_id=plan['experiment_id'],kind=plan['kind'],pairs=pairs,
                complete=all(p['complete'] for p in pairs),all_starts_matched=all(p['initial_states_match'] for p in pairs),
                limits='Matched saved-start evaluation; identical starts need not produce identical outcomes. Technical failures are not defeats.')
    write(root/'comparison-report.json',report)
    return report

def run(args):
    import batch
    root=args.output.resolve();plan=read(root/'plan.json')
    glyphs=freeze_glyphs(root,getattr(args,'glyph_template',None) or Path(os.environ.get('LOCALAPPDATA','.'))/'CivAutoPlayer/glyphs.json')
    identity=dict(plan_sha256=digest(root/'plan.json'),bot_sha256=digest(args.bot),glyphs_sha256=digest(glyphs),
                  dosbox_sha256=digest(args.dosbox),base_config_sha256=digest(args.base_config),
                  background_window=bool(getattr(args,'background_window',False)),game_assets=game_hashes(args.game_dir))
    if 'reliability_environment' in plan:
        identity['reliability_environment'] = plan['reliability_environment']
    arms = plan.get('build_arms', {})
    if arms:
        if set(arms) != {'A', 'B'} or any(digest(arm['bot']) != arm['sha256'] for arm in arms.values()):
            raise ValueError('Build comparison arms do not match their frozen checksums')
        identity['build_arms'] = arms
    if plan.get('rule')=='learned_defense_priority':
        if not getattr(args,'defense_model',None):raise ValueError('Learned-defense trial requires a frozen model')
        identity['defense_model_sha256']=digest(args.defense_model)
    if plan.get('kind')=='ab_rule':
        identity['controller_sources']={name:digest(Path(__file__).with_name(name)) for name in ('paired_comparison.py','batch.py','desktop_comparison.py','expansion_trial.py','research_budget.py','scout_trial.py','monarchy_trial.py','turn_accounting.py','village_trial.py','learned_defense.py','defense_trial.py','donor_safety.py')}
    frozen=root/'execution.json'
    if frozen.exists() and read(frozen)!=identity:raise ValueError('Frozen experiment inputs changed')
    write(frozen,identity)
    for job in plan['jobs']:
        if (root/'STOP').exists():break
        folder=root/'jobs'/job['job_id']
        if (folder/'result.json').exists():continue
        if folder.exists():raise ValueError('Interrupted job retained; review it rather than silently rerunning')
        start=next(s for s in plan['starts'] if s['start_id']==job['start_id'])
        source=root/'starts'/job['start_id']
        if digest(source/'CIVIL0.SVE')!=start['save_sha256'] or digest(source/'CIVIL0.MAP')!=start['map_sha256']:
            raise ValueError('Starting position changed')
        game=folder/'game'
        copy_game_assets(args.game_dir,game)
        shutil.copyfile(source/'CIVIL0.SVE',game/'CIVIL0.SVE');shutil.copyfile(source/'CIVIL0.MAP',game/'CIVIL0.MAP')
        appdata=folder/'appdata';private_glyphs=appdata/'CivAutoPlayer/glyphs.json'
        private_glyphs.parent.mkdir(parents=True);shutil.copyfile(glyphs,private_glyphs)
        arm = arms.get(job['replica'], {})
        context=dict(experiment_id=plan['experiment_id'],job_id=job['job_id'],start_id=job['start_id']+(f"-r{job['repeat']:02d}" if plan.get('repeats',1)>1 else ''),
                     replica=job['replica'],kind=plan['kind'],save_sha256=start['save_sha256'],map_sha256=start['map_sha256'],
                     profile=job.get('profile',plan['profile']),variant=job.get('variant','control'),repeat=job.get('repeat',1),
                     rule=plan.get('rule'),city_roads=job.get('city_roads','off'),
                     bot_sha256=arm.get('sha256', identity['bot_sha256']),game_assets_sha256=hashlib.sha256(json.dumps(identity['game_assets'],sort_keys=True).encode()).hexdigest(),
                     glyphs_sha256=identity['glyphs_sha256'],appdata=str(appdata.resolve()),
                     dosbox_sha256=identity['dosbox_sha256'],base_config_sha256=identity['base_config_sha256'],
                     bot_seed=job['seed'],slot=0,game_dir=str(game.resolve()))
        write(folder/'context.json',context)
        if plan.get('rule')=='learned_defense_priority':
            context['defense_model_sha256']=identity['defense_model_sha256'];write(folder/'context.json',context)
        settings=SimpleNamespace(**vars(args));settings.game_dir=game;settings.stop=root/'STOP'
        settings.bot = Path(arm['bot']) if arm else args.bot
        settings.comparison_context=folder/'context.json';settings.turns=plan['turns'];settings.seed=job['seed']-1
        settings.bot_environment={**arm.get('environment', {}), **plan.get('reliability_environment', {}),
                                  'LOCALAPPDATA':str(appdata.resolve())}
        settings.difficulty='prince';settings.brain=None;settings.brain_cpu=False;settings.bot_profile=job.get('profile',plan['profile'])
        settings.split='eval';settings.production_memory=None;settings.background_window=getattr(args,'background_window',False)
        settings.batch_deadline=float('inf')
        print('Starting paired job '+job['job_id'],flush=True)
        write(root/'batch.json',dict(settings=dict(bot_profile=settings.bot_profile),phase='paired_comparison',
                                    active_attempt=job['job_id'],attempts=[r for r in plan['jobs'] if (root/'jobs'/r['job_id']/'result.json').exists()]))
        result=batch.run_attempt(settings,folder/'attempt',1)
        write(folder/'result.json',result);summarize(root,plan)
        if result['outcome'] not in ('horizon','defeat'):
            print('Comparison paused for review: '+result['reason'],flush=True)
            break
    report=summarize(root,plan)
    write(root/'batch.json',dict(settings=dict(bot_profile=plan['profile']),phase='complete' if report['complete'] else 'needs_attention',
                                attempts=[r for r in plan['jobs'] if (root/'jobs'/r['job_id']/'result.json').exists()]))
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    prep=sub.add_parser('prepare');prep.add_argument('--output',type=Path,required=True)
    prep.add_argument('--save',type=Path,action='append',required=True);prep.add_argument('--turns',type=int,default=10)
    prep.add_argument('--profile-a',default='balanced');prep.add_argument('--profile-b',default='balanced')
    prep.add_argument('--variant-b',default='control');prep.add_argument('--repeats',type=int,default=1)
    execute=sub.add_parser('run');execute.add_argument('--output',type=Path,required=True)
    for name in ('bot','dosbox','base-config','game-dir'):execute.add_argument('--'+name,type=Path,required=True)
    execute.add_argument('--stall-seconds',type=int,default=600);execute.add_argument('--max-seconds',type=int,default=1200)
    execute.add_argument('--background-window',action='store_true',help='Windows background capture/input; use one fixed backend for the experiment')
    execute.add_argument('--glyph-template',type=Path,help='stable initial OCR dictionary to freeze for every replica')
    execute.add_argument('--defense-model',type=Path,help='frozen model shared by both learned-defense trial arms')
    args=parser.parse_args()
    print(json.dumps(prepare(args.output,args.save,args.turns,args.profile_a,args.profile_b,args.variant_b,args.repeats) if args.command=='prepare' else run(args),indent=2))

if __name__=='__main__':main()
