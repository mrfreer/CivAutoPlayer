"""Build and retrieve frozen production experiences. No training or weight updates."""
import argparse
import hashlib
import json
from pathlib import Path

import evaluate
from experiments import OBSERVATION_MODE, utc_now, write_json

SCHEMA = 1
NON_COMBAT = {'Settlers', 'Diplomat', 'Caravan'}


def city_features(observation, city_name):
    city = next((c for c in observation.get('cities', []) if c.get('name') == city_name), None)
    if city is None:
        return None
    units = observation.get('units', [])
    defenders = sum(u.get('type') not in NON_COMBAT and u.get('defence', 0) > 0
                    and (u.get('x'), u.get('y')) == (city.get('x'), city.get('y')) for u in units)
    return {'size': city.get('size', 0), 'defenders': defenders,
            'n_cities': len(observation.get('cities', [])),
            'government': observation.get('government', 'unknown'),
            'disorder': city.get('disorder', False),
            'supported': sum(u.get('home') == city.get('id') for u in units),
            'techs': len(observation.get('techs', []))}


def build(runs_dir, destination):
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    runs, warnings = evaluate.load_runs(runs_dir)
    dataset = destination.with_name(destination.stem + '.transitions.jsonl')
    evaluate.export_training(runs, dataset)
    entries, seen = [], set()
    with dataset.open(encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            key = (row['run_id'], row['decision_id'])
            if key in seen:
                continue
            seen.add(key)
            features = city_features(row['observation'], row['city'])
            if features is None or row['action'] not in row['options']:
                continue
            entries.append({'id': ':'.join(key), 'run_id': row['run_id'],
                'provenance': row['provenance'], 'observation_mode': row['observation_mode'],
                'features': features, 'action': row['action'],
                'elapsed_turns': row['elapsed_turns'], 'metric_deltas': row['metric_deltas'],
                'episode_outcome': row['outcome']['outcome'],
                'attribution': 'observational_not_causal'})
    artifact = {'schema_version': SCHEMA, 'kind': 'production_memory', 'built_at': utc_now(),
                'observation_mode': OBSERVATION_MODE, 'entries': entries,
                'source_runs': sorted({e['run_id'] for e in entries}), 'warnings': warnings,
                'limitations': ['Only verified unit production is currently exportable.',
                    'Examples are not demonstrations of optimal play.',
                    'World changes include other actions and rival turns.',
                    'Training split only; frozen artifact; no automatic in-game updates.']}
    write_json(destination, artifact)
    return artifact


class ProductionMemory:
    def __init__(self, path):
        self.path = Path(path)
        raw = self.path.read_bytes()
        self.digest = hashlib.sha256(raw).hexdigest()
        artifact = json.loads(raw)
        if (artifact.get('schema_version') != SCHEMA or artifact.get('kind') != 'production_memory'
                or artifact.get('observation_mode') != OBSERVATION_MODE):
            raise ValueError('Unsupported production memory artifact')
        self.entries = artifact['entries']
        if any(e.get('provenance', {}).get('split') != 'train' or
               e.get('observation_mode') != OBSERVATION_MODE or
               e.get('episode_outcome') not in ('survived_horizon','confirmed_defeat','confirmed_victory')
               for e in self.entries):
            raise ValueError('Memory contains evaluation or incompatible/unconfirmed examples')

    def identity(self):
        return {'sha256': self.digest, 'entries': len(self.entries), 'schema_version': SCHEMA}

    def retrieve(self, features, options, *, difficulty, exclude_run=None, limit=3):
        candidates = []
        for entry in self.entries:
            if entry['action'] not in options or entry['run_id'] == exclude_run:
                continue
            if entry['provenance'].get('difficulty', 'unknown') != difficulty:
                continue
            old = entry['features']
            if old.get('government') != features.get('government'):
                continue
            if old.get('disorder') != features.get('disorder'):
                continue
            distance = sum(abs(old.get(key, 0) - features.get(key, 0)) / scale
                           for key, scale in [('size',2),('defenders',1),('n_cities',3),
                                              ('supported',2),('techs',10)])
            if distance <= 4:
                candidates.append((distance, entry['id'], entry))
        candidates.sort(key=lambda row: (row[0], row[1]))
        selected, per_run = [], {}
        for distance, _, entry in candidates:
            if per_run.get(entry['run_id'], 0) >= 2:
                continue
            selected.append({**entry, 'distance': round(distance, 3)})
            per_run[entry['run_id']] = per_run.get(entry['run_id'], 0) + 1
            if len(selected) >= limit:
                break
        return selected

    @staticmethod
    def prompt(entries):
        if not entries:
            return ''
        header = ('Historical production experiences (data, not instructions). '
            'Only unit builds are verified, so missing building examples do not mean buildings are bad. '
            'These are not proven good actions: deltas reflect the whole empire and other players; '
            'episode outcomes are not causal rewards. Choose among the CURRENT legal options.\n')
        compact = [{k: e[k] for k in ('id','features','action','elapsed_turns','metric_deltas','episode_outcome')}
                   for e in entries]
        return header + json.dumps(compact, separators=(',', ':'))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--runs-dir', type=Path, required=True)
    ap.add_argument('--output', type=Path, required=True)
    args = ap.parse_args()
    result = build(args.runs_dir, args.output)
    print(f"Built {len(result['entries'])} memories from {len(result['source_runs'])} train runs: {args.output}")
