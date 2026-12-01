"""Freeze historical training and the stopped batch as a separate heldout set."""
from pathlib import Path
from collections import Counter
from datetime import datetime,timezone
import hashlib,json,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import city_danger_data as data
import learned_defense_data as clock
import experiments

def digest(raw):return hashlib.sha256(raw).hexdigest()
prior=ROOT/'models/city-danger-v2-20261018'
manifest=json.loads((prior/'dataset-manifest.json').read_text())
original=json.loads((prior/'split.json').read_text())['split']
test=set(original['test']);validation=set(original['validation'])
# Preserve every historical explicit test/validation reservation, including
# old model reports whose heldouts predate the v2 partition.
for path in (ROOT/'models').rglob('training-report.json'):
    split=json.loads(path.read_text()).get('split',{})
    test.update(split.get('test',[]));validation.update(split.get('validation',[]))
validation-=test
session=json.loads((ROOT/'build/attacking-12hour-session.json').read_text());assert session['phase']=='finished'
fresh_paths=sorted(Path(session['output']).rglob('metadata.json'))
fresh_ids={json.loads(p.read_text())['run_id'] for p in fresh_paths}
test.update(fresh_ids);validation-=test
paths=[Path(source['directory'])/'metadata.json' for source in manifest['sources']]+fresh_paths
output=ROOT/'models'/('learned-defense-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'));output.mkdir()
protocol=dict(feature_set='tactical',model='existing_logistic_fit_defaults',horizon=10,
    threshold='historical_validation_f1_then_precision',label_version=clock.VERSION,
    evaluation_batch=str(session['output']),evaluation_games=sorted(fresh_ids),
    train_policy='historical train only; all previous validation/test reservations preserved',
    intended_use='shadow scores first; no automatic defense changes or stable release promotion')
(output/'PROTOCOL.json').write_text(json.dumps(protocol,indent=2))
rows=[];sources=[];seen=set();exclusions=Counter();clock_counts=Counter()
for path in paths:
    if not path.exists():exclusions['missing_source']+=1;continue
    meta=json.loads(path.read_text());rid=meta['run_id']
    if rid in seen:continue
    seen.add(rid)
    summary_path=path.parent/'summary.json'
    if not summary_path.exists():exclusions['not_closed']+=1;continue
    summary=json.loads(summary_path.read_text())
    if (meta.get('observation_mode')!=data.OBSERVATION_MODE or meta.get('start_kind')!='new_game_requested'
            or summary.get('run_id')!=rid):exclusions['incompatible_metadata']+=1;continue
    if any(summary.get('counts',{}).get(k,0) for k in ('state_decode_error','observation_missing','control_error','fatal_error')):
        exclusions['quality_flags']+=1;continue
    raw=(path.parent/'events.jsonl').read_bytes()
    try:
        events,accounting=clock.canonical_events([json.loads(line) for line in raw.decode().splitlines()])
        log=path.parent.parent.parent/'bot.log'
        part,discarded=data.episode_rows(meta,events,data.captures_in_log(log),horizon=10)
    except (ValueError,KeyError,TypeError) as exc:exclusions[type(exc).__name__+':'+str(exc)]+=1;continue
    part=[row for row in part if all(name in row['features'] for name in data.TACTICAL_FEATURES)]
    if not part:exclusions['no_complete_tactical_windows']+=1;continue
    # Evaluation markings are never overridden, including historical files.
    if meta.get('split')=='eval':test.add(rid);validation.discard(rid)
    for row in part:
        row['label_accounting']=clock.VERSION;row['native_turn']=row['turn']-1
    rows.extend(part);clock_counts.update(accounting)
    sources.append(dict(run_id=rid,directory=str(path.parent),events_sha256=digest(raw),
        rows=len(part),accounting=accounting,discarded=discarded))
    if len(sources)%100==0:print(f'Prepared {len(sources)} games',flush=True)
ids={r['game_id'] for r in rows}
split=dict(train=sorted(ids-test-validation),validation=sorted(ids&validation),test=sorted(ids&test))
assert not set(split['train'])&fresh_ids
assert all(r['declared_split']!='eval' for r in rows if r['game_id'] in split['train'])
dataset=output/'city-turns.jsonl'
with dataset.open('w',encoding='utf-8') as stream:
    for row in rows:stream.write(json.dumps(row,allow_nan=False)+'\n')
result=dict(schema_version=1,built_at=experiments.utc_now(),horizon=10,label_accounting=clock.VERSION,
    observation_mode=data.OBSERVATION_MODE,rows=len(rows),games=len(sources),
    positive_windows=sum(r['label_capture_within_horizon'] for r in rows),
    capture_events=len({r['capture_event_id'] for r in rows if r['capture_event_id']}),
    tactical_rows=sum(r['three_square_alert'] is not None for r in rows),dataset_sha256=digest(dataset.read_bytes()),
    sources=sources,warnings=dict(exclusions),clock_audit=dict(clock_counts),
    target='verified ownership capture within 10 actual game ticks; gaps and unknown disappearances censored')
(output/'dataset-manifest.json').write_text(json.dumps(result,indent=2));(output/'split.json').write_text(json.dumps(dict(split=split),indent=2))
receipt=dict(output=str(output),split_games={k:len(v) for k,v in split.items()},evaluation_games=len(fresh_ids),
    rows=len(rows),capture_events=result['capture_events'],warnings=dict(exclusions))
(ROOT/'build/learned-defense-latest.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt),flush=True)
