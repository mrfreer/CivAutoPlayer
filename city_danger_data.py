"""Censored city/turn capture labels for an offline ten-turn danger predictor."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re

from experiments import OBSERVATION_MODE, utc_now, write_json

HORIZON = 10
OWN_FEATURES = ['size', 'defenders', 'defence_sum', 'best_defence', 'veteran_defenders',
    'supported', 'empire_cities', 'log_gold', 'techs', 'disorder', 'log_shields',
    'food', 'year_thousands', 'nearest_friendly', 'anarchy', 'monarchy']
TACTICAL_FEATURES = OWN_FEATURES + ['enemies_3', 'enemy_attack_3', 'enemies_6',
                                  'enemy_attack_6', 'nearest_enemy']
CAPTURE = re.compile(r'CHRONICLE (\d+) (BC|AD): LOST (.+?) \(size \d+\) to (.+?);')


def key(city):
    return city['id'], city['x'], city['y']


def distance(a, b):
    dx = abs(a['x']-b['x']) % 80
    return max(min(dx, 80-dx), abs(a['y']-b['y']))


def features(observation, city):
    units = observation['units']
    defenders = [u for u in units if u.get('defence', 0) > 0 and
                 u.get('type') not in ('Settlers','Diplomat','Caravan') and
                 (u.get('x'),u.get('y')) == (city['x'],city['y'])]
    others = [c for c in observation['cities'] if key(c) != key(city)]
    result = dict(size=city['size'], defenders=len(defenders),
        defence_sum=sum(u['defence'] for u in defenders),
        best_defence=max((u['defence'] for u in defenders), default=0),
        veteran_defenders=sum(bool(u.get('veteran')) for u in defenders),
        supported=sum(u.get('home') == city['id'] for u in units),
        empire_cities=len(observation['cities']), log_gold=math.log1p(max(0,observation['gold'])),
        techs=len(observation['techs']), disorder=int(city['disorder']),
        log_shields=math.log1p(max(0,city['shields'])), food=city['food'],
        year_thousands=observation['year']/1000,
        nearest_friendly=min((distance(city,c) for c in others), default=20),
        anarchy=int(observation['government']=='Anarchy'),
        monarchy=int(observation['government']=='Monarchy'))
    telemetry = observation.get('city_danger', {})
    available = telemetry.get('version') == 1 and telemetry.get('available') is True
    baseline = None
    if available:
        near = [u for u in telemetry['hostile_units'] if distance(u,city) <= 3]
        all_near = [u for u in telemetry['hostile_units'] if distance(u,city) <= 6]
        result.update(enemies_3=len(near), enemy_attack_3=sum(u['attack'] for u in near),
            enemies_6=len(all_near), enemy_attack_6=sum(u['attack'] for u in all_near),
            nearest_enemy=min((distance(city,u) for u in all_near), default=7))
        # Transparent alert proxy, not a claim to reproduce every garrison rule.
        baseline = int(bool(near))
    return result, baseline


def timeline(events):
    decision_observations = {r['observation_id'] for r in events if r['type']=='decision'}
    turns = {}
    for row in events:
        if (row['type']=='observation' and row.get('observation') is not None
                and row.get('periodic', True) and row['observation_id'] not in decision_observations
                and row['turn'] > 0):
            turns.setdefault(row['turn'], row['observation'])
    return turns


def captures_in_log(log_path):
    captures = {}
    if not log_path.exists():
        return captures
    for line in log_path.read_text(encoding='utf-8', errors='replace').splitlines():
        hit = CAPTURE.search(line)
        if hit and not hit[4].startswith('nobody'):
            year = int(hit[1]) * (-1 if hit[2]=='BC' else 1)
            captures[(year,hit[3])] = {'source':'chronicle_decoded_ownership',
                                      'new_owner':hit[4], 'line':line}
    return captures


def capture_evidence(after, city, capture_log):
    telemetry = after.get('city_danger', {})
    if telemetry.get('available'):
        now = next((c for c in telemetry['world_cities'] if key(c)==key(city)), None)
        if now is not None and now['owner'] != after['civ']:
            return {'source':'structured_decoded_ownership', 'new_owner':now['owner']}
    return capture_log.get((after['year'],city['name']))


def episode_rows(metadata, events, capture_log, horizon=HORIZON):
    turns = timeline(events)
    rows, discarded = [], Counter()
    for turn, observation in sorted(turns.items()):
        for city in observation['cities']:
            label, proof, event_id = None, None, None
            for step in range(1,horizon+1):
                later = turns.get(turn+step)
                if later is None:
                    discarded['censored_or_gap'] += 1
                    break
                if not any(key(c)==key(city) for c in later['cities']):
                    proof = capture_evidence(later, city, capture_log)
                    if proof:
                        label = 1
                        event_id = f"{metadata['run_id']}:{city['id']}:{city['x']}:{city['y']}:{turn+step}"
                    else:
                        discarded['ambiguous_disappearance'] += 1
                    break
                if step == horizon:
                    label = 0
            if label is None:
                continue
            x, baseline = features(observation, city)
            rows.append({'schema_version':1, 'game_id':metadata['run_id'],
                'declared_split':metadata.get('split','train'), 'turn':turn,
                'city_key':list(key(city)), 'city_name':city['name'],
                'label_capture_within_horizon':label, 'horizon':horizon,
                'features':x, 'three_square_alert':baseline,
                'capture_event_id':event_id, 'label_evidence':proof,
                'source_code':metadata.get('code',{}).get('id'),
                'observation_mode':metadata['observation_mode']})
    return rows, dict(discarded)


def build(root, output, horizon=HORIZON):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    rows, sources, warnings, seen = [], [], [], set()
    for path in sorted(Path(root).rglob('metadata.json')):
        try:
            meta = json.loads(path.read_text(encoding='utf-8'))
            summary_path = path.parent/'summary.json'
            if not summary_path.exists():
                continue  # freeze only closed recordings; do not race active writers
            summary = json.loads(summary_path.read_text(encoding='utf-8'))
            if (meta.get('schema_version') != 1 or summary.get('run_id') != meta['run_id']
                    or meta.get('observation_mode') != OBSERVATION_MODE
                    or meta.get('start_kind') != 'new_game_requested'):
                continue
            if meta['run_id'] in seen:
                continue
            seen.add(meta['run_id'])
            if any(summary.get('counts',{}).get(k,0) for k in
                   ('state_decode_error','observation_missing','control_error','fatal_error')):
                warnings.append(f"{meta['run_id']}: observation/control quality flags; excluded")
                continue
            event_path = path.parent/'events.jsonl'
            raw = event_path.read_bytes()
            events = [json.loads(line) for line in raw.decode('utf-8').splitlines()]
            log_path = path.parent.parent.parent/'bot.log'
            batch_rows, discarded = episode_rows(meta, events, captures_in_log(log_path), horizon)
            if not batch_rows:
                continue
            rows.extend(batch_rows)
            sources.append({'run_id':meta['run_id'], 'directory':str(path.parent.resolve()),
                'events_sha256':hashlib.sha256(raw).hexdigest(),
                'log_sha256':hashlib.sha256(log_path.read_bytes()).hexdigest() if log_path.exists() else None,
                'rows':len(batch_rows), 'positive_windows':sum(r['label_capture_within_horizon'] for r in batch_rows),
                'capture_events':len({r['capture_event_id'] for r in batch_rows if r['capture_event_id']}),
                'discarded':discarded})
        except (OSError,ValueError,KeyError,TypeError) as exc:
            warnings.append(f'{path.parent.name}: excluded ({type(exc).__name__}: {exc})')
    dataset = output/'city-turns.jsonl'
    with dataset.open('w',encoding='utf-8') as stream:
        for row in rows:
            stream.write(json.dumps(row,allow_nan=False)+'\n')
    manifest = {'schema_version':1, 'built_at':utc_now(), 'horizon':horizon,
        'target':'observed capture within horizon; destruction/unknown disappearances censored',
        'observation_mode':OBSERVATION_MODE, 'rows':len(rows),
        'positive_windows':sum(r['label_capture_within_horizon'] for r in rows),
        'capture_events':len({r['capture_event_id'] for r in rows if r['capture_event_id']}),
        'games':len(sources), 'tactical_rows':sum(r['three_square_alert'] is not None for r in rows),
        'dataset_sha256':hashlib.sha256(dataset.read_bytes()).hexdigest(),
        'sources':sources, 'warnings':warnings}
    write_json(output/'dataset-manifest.json',manifest)
    return rows, manifest


if __name__ == '__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--runs-dir',type=Path,default=Path('batches'))
    ap.add_argument('--output',type=Path,default=Path('models/city-danger-v0'))
    args=ap.parse_args()
    _,m=build(args.runs_dir,args.output)
    print(f"Built {m['rows']} city/turn rows, {m['capture_events']} capture events, {m['games']} games")
