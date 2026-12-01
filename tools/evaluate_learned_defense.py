"""Evaluate the already frozen candidate; never tune on this stopped batch."""
from pathlib import Path
import json,sys,hashlib
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import city_danger_model as models
import learned_defense

receipt=json.loads((ROOT/'build/learned-defense-latest.json').read_text());folder=Path(receipt['output'])
model=json.loads((folder/'model.json').read_text());protocol=json.loads((folder/'PROTOCOL.json').read_text())
ids=set(protocol['evaluation_games']);split=json.loads((folder/'split.json').read_text())['split']
assert not ids&set(split['train']) and not ids&set(split['validation'])
rows=[json.loads(line) for line in (folder/'city-turns.jsonl').read_text().splitlines()]
fresh=[r for r in rows if r['game_id'] in ids]
prior=json.loads((ROOT/'models/city-danger-v2-20261018/tactical/model.json').read_text())
advisor=learned_defense.Advisor(folder/'model.json')
current=models.evaluate(model,fresh);previous=models.evaluate(prior,fresh)
predictions=[]
scores=models.scores(model,fresh)
for row,score in zip(fresh,scores):
    predictions.append(dict(game_id=row['game_id'],city_key=row['city_key'],native_turn=row['native_turn'],
        score=float(score),alert=bool(score>=model['threshold']),label=row['label_capture_within_horizon'],capture_event_id=row['capture_event_id']))
with (folder/'stopped-batch-predictions.jsonl').open('w') as stream:
    for row in predictions:stream.write(json.dumps(row)+'\n')
events={}
for row in predictions:
    if row['capture_event_id']:
        tick=int(row['capture_event_id'].rsplit(':',1)[1])-1
        item=events.setdefault(row['capture_event_id'],dict(game_id=row['game_id'],city_key=row['city_key'],capture_native_turn=tick,alert_lead_turns=[]))
        if row['alert']:item['alert_lead_turns'].append(tick-row['native_turn'])
result=dict(model_sha256=advisor.digest,label_accounting=model['label_accounting'],feature_set=model['feature_set'],
    train_games=len(split['train']),validation_games=len(split['validation']),test_games=len(split['test']),
    new_batch_never_trained=True,threshold=model['threshold'],current_batch=current,previous_model_current_batch=previous,
    capture_events=list(events.values()),deployment='shadow_only',changes_game_actions=False,
    baseline_events_alerted=len({r['capture_event_id'] for r in fresh if r['capture_event_id'] and r['three_square_alert']}),
    baseline_limit='The three-square alert is a transparent proxy, not a complete reproduction of current defense decisions.',
    causal_limit='Predictive performance does not establish that reallocating defenders improves survival or expansion.')
(folder/'fresh-evaluation.json').write_text(json.dumps(result,indent=2));receipt.update(model_sha256=advisor.digest,trained=True,evaluation=str(folder/'fresh-evaluation.json'),mode='shadow')
(ROOT/'build/learned-defense-latest.json').write_text(json.dumps(receipt,indent=2))
print(json.dumps(result,indent=2))
