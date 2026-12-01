"""Offline latency/validity checks on saved production prompts; never controls Civ."""
import argparse
import json
from pathlib import Path
import statistics
import time

import brain
import production_memory
from experiments import utc_now, write_json


def saved_cases(root, samples):
    cases = []
    for path in sorted(Path(root).rglob('events.jsonl')):
        metadata = json.loads((path.parent / 'metadata.json').read_text(encoding='utf-8'))
        observations = {}
        for line in path.read_text(encoding='utf-8').splitlines():
            row = json.loads(line)
            if row['type'] == 'observation':
                observations[row['observation_id']] = row['observation']
            elif row['type'] == 'decision' and row['trace'].get('prompt_state'):
                observation = observations.get(row['observation_id'])
                features = production_memory.city_features(observation, row['city']) if observation else None
                if features is None:
                    continue
                # Remove previously retrieved context before constructing either arm.
                prompt = row['trace']['prompt_state'].split('\n\nHistorical production experiences')[0]
                cases.append(dict(run_id=metadata['run_id'], decision_id=row['decision_id'],
                    city=row['city'], state=prompt, features=features, options=row['options'],
                    difficulty=metadata.get('difficulty', 'unknown'),
                    fallback=row['trace']['rules_pick']))
    if len(cases) <= samples:
        return cases
    indices = [round(i * (len(cases)-1) / (samples-1)) for i in range(samples)] if samples > 1 else [0]
    return [cases[i] for i in indices]


def report(path, data):
    lines = ['# Local model production benchmark', '',
        'Saved-prompt development test, not a paired gameplay evaluation or proof of stronger strategy.',
        'A valid legal choice is not necessarily a good choice. Rule agreement is only diagnostic.', '',
        f"Model: {data['model']}; CPU only: {data['cpu_only']}; request budget: {data['timeout']} seconds.",
        f"Memory: {data['memory']['sha256']}", '',
        '| Mode | Valid / requests | Mean seconds | Max seconds | Rule agreement |',
        '|---|---:|---:|---:|---:|']
    for mode in ('without_memory', 'with_memory'):
        rows = [r for r in data['results'] if r['mode'] == mode]
        if rows:
            valid = [r for r in rows if r['source'] == 'model']
            lines.append(f"| {mode} | {len(valid)}/{len(rows)} | "
                f"{statistics.mean(r['seconds'] for r in rows):.2f} | "
                f"{max(r['seconds'] for r in rows):.2f} | "
                f"{sum(r['choice'] == r['rules_pick'] for r in valid)}/{len(valid)} |")
    lines += ['', '## Individual requests', '',
              '| Case | Mode | Examples | Source | Seconds | Choice |', '|---|---|---:|---|---:|---|']
    for r in data['results']:
        lines.append(f"| {r['case_id']} | {r['mode']} | {len(r['example_ids'])} | "
                     f"{r['source']} | {r['seconds']} | {r['choice']} |")
    path.write_text('\n'.join(lines)+'\n', encoding='utf-8')


def run(args):
    args.output.mkdir(parents=True, exist_ok=True)
    cases = saved_cases(args.episodes, args.samples)
    if not cases:
        raise ValueError('No saved production model prompts found')
    memory = production_memory.ProductionMemory(args.memory)
    data = dict(started_at=utc_now(), model=args.model, model_identity=brain.model_identity(args.model),
                cpu_only=args.cpu, timeout=args.timeout, memory=memory.identity(), results=[])
    # Warm-up is reported separately; each measured request has a fresh client,
    # so the failure cooldown cannot masquerade as an actual model response.
    warm = brain.Brain(args.model, timeout=args.timeout, log=lambda s: print(s, flush=True))
    warm.path = str(args.output / 'raw-decisions.jsonl')
    warm.cpu_only = args.cpu
    warm.ask('warm-up', 'A size 1 city has no defender.', ['Militia','Settlers'], 'Militia')
    data['warmup'] = warm.last_result
    for index, case in enumerate(cases):
        # Alternate arm order to reduce consistent first-request caching bias.
        modes = ['without_memory','with_memory'] if index % 2 == 0 else ['with_memory','without_memory']
        for mode in modes:
            entries = memory.retrieve(case['features'], case['options'],
                difficulty=case['difficulty'], exclude_run=case['run_id']) if mode == 'with_memory' else []
            state = case['state']
            if entries:
                state += '\n\n' + memory.prompt(entries)
            print(f"Case {index+1}/{len(cases)}: {mode}, {len(entries)} examples", flush=True)
            client = brain.Brain(args.model, timeout=args.timeout, log=lambda s: print(s, flush=True))
            client.path = str(args.output / 'raw-decisions.jsonl')
            client.cpu_only = args.cpu
            client.ask(f"What should {case['city']} build next?", state, case['options'], case['fallback'])
            row = {**client.last_result, 'case_id': f"{case['run_id']}:{case['decision_id']}",
                   'mode': mode, 'example_ids': [e['id'] for e in entries]}
            data['results'].append(row)
            write_json(args.output / 'results.json', data)
            report(args.output / 'REPORT.md', data)
            print(f"  -> {row['source']}: {row['choice']} in {row['seconds']}s", flush=True)
    data['finished_at'] = utc_now()
    write_json(args.output / 'results.json', data)
    report(args.output / 'REPORT.md', data)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--model', default='qwen3:4b-instruct')
    ap.add_argument('--episodes', type=Path, required=True)
    ap.add_argument('--memory', type=Path, default=Path('memory/production-v1.json'))
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--samples', type=int, default=6)
    ap.add_argument('--timeout', type=float, default=20)
    ap.add_argument('--cpu', action='store_true')
    args = ap.parse_args()
    if args.samples < 1 or args.timeout <= 0:
        ap.error('Samples and timeout must be positive')
    run(args)
