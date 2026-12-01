"""Read-only gameplay evaluation at fixed native-turn horizons; no game inputs."""
import argparse
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import outcomes
import paired_comparison as paired
from capture_objective import Tracker

VERSION = 'gameplay_city_turns_v1'
CLOCK = 'native_game_turn_counter_v1'


def score(events, summary, metadata, horizon=200):
    """Left-boundary sum: city counts at elapsed ticks 0..H-1.

    First periodic observation at each native tick wins. Missing ticks are never
    interpolated. Confirmed defeat assigns zero utility from the defeat tick
    onward, but does not fill gaps before it. Technical endings remain censored.
    """
    if type(horizon) is not int or horizon < 1:
        raise ValueError('Need a positive integer horizon')
    events = list(events)
    starts = [e for e in events if e.get('type') == 'comparison_start_verified']
    origin = starts[0].get('native_turn') if len(starts) == 1 else None
    rows = {}
    issues = []
    previous = None
    capture = Tracker()
    for e in events:
        capture.event(e)
        if e.get('type') != 'observation' or not e.get('periodic', True):
            continue
        o = e.get('observation') or {}
        clock = o.get('clock') or {}
        native = o.get('native_turn')
        t = clock.get('elapsed_turns')
        if (type(origin) is not int or type(native) is not int or type(t) is not int
                or clock.get('version') != CLOCK or clock.get('native_turn') != native
                or clock.get('origin_native_turn') != origin or native-origin != t):
            issues.append('invalid_native_observation_clock')
            continue
        if previous is not None and native < previous:
            issues.append('native_clock_reversed')
        previous = native
        metrics = o.get('metrics', {})
        if not all(type(metrics.get(k)) is int and metrics[k] >= 0
                   for k in ('cities', 'population', 'techs', 'disorder_cities')):
            issues.append('missing_or_invalid_metrics')
            continue
        if 0 <= t <= horizon:
            rows.setdefault(t, dict(metrics))
    label = outcomes.classify(metadata, summary)['outcome']
    errors = sum(summary.get('counts', {}).get(k, 0) for k in (
        'control_error', 'fatal_error', 'state_decode_error', 'observation_missing', 'action_mismatch'))
    clock = summary.get('game_clock') or {}
    elapsed = clock.get('elapsed_turns')
    clock_ok = (type(origin) is int and clock.get('origin_native_turn') == origin
                and type(elapsed) is int and elapsed >= 0
                and clock.get('native_turn') == origin+elapsed
                and summary.get('turn_accounting') == CLOCK)
    if not clock_ok:
        issues.append('invalid_final_native_clock')
    defeat_tick = elapsed if label == 'confirmed_defeat' and clock_ok else None
    exact_end = (label == 'survived_horizon' and elapsed == horizon
                 and summary.get('horizon_exact') is True
                 and summary.get('final_observation_at_boundary') is True and horizon in rows)
    defeated = defeat_tick is not None and defeat_tick <= horizon
    required = range(min(horizon, defeat_tick) if defeated else horizon)
    missing = [t for t in required if t not in rows]
    if missing:
        issues.append('missing_native_observations')
    if not (exact_end or defeated):
        issues.append('censored_or_nonexact_ending')
    if errors:
        issues.append('technical_errors')
    if not rows or 0 not in rows:
        issues.append('missing_initial_observation')
    valid = not issues
    partial = sum(rows[t]['cities'] for t in required if t in rows)
    checkpoints = {}
    for t in sorted(set((50, 100, horizon))):
        if t > horizon:
            continue
        if defeated and t >= defeat_tick:
            checkpoints[str(t)] = dict(status='defeated', metrics=None)
        elif t in rows:
            checkpoints[str(t)] = dict(status='observed', metrics=rows[t],
                techs_gained=rows[t]['techs']-rows[0]['techs'] if 0 in rows else None)
        else:
            checkpoints[str(t)] = dict(status='missing', metrics=None)
    return dict(version=VERSION, horizon=horizon, valid=valid, issues=sorted(set(issues)),
        outcome=label, survived_horizon=bool(exact_end and valid), defeat_tick=defeat_tick,
        city_turns=partial if valid else None, observed_city_turns_partial=partial,
        observed_ticks=len(rows), missing_ticks=missing, checkpoints=checkpoints,
        disorder_city_turns=sum(rows[t]['disorder_cities'] for t in required if t in rows) if valid else None,
        control_errors=errors, ownership=capture.status(),
        limits='First periodic snapshot per native tick; no gap interpolation. Post-defeat city utility is zero. '
               'Population is summed city sizes; technology gains include all sources. '
               'Ownership evidence and combat corroboration are reported separately; no victory claim.')


def episode(folder, horizon):
    events = [json.loads(line) for line in (folder/'events.jsonl').read_text(encoding='utf-8').splitlines()]
    return score(events, paired.read(folder/'summary.json'), paired.read(folder/'metadata.json'), horizon)


def comparison(folder, horizon=200):
    plan = paired.read(folder/'plan.json')
    runs = []
    for job in plan['jobs']:
        directory = folder/'jobs'/job['job_id']
        candidates = list(directory.glob('attempt/episodes/*/summary.json'))
        result = paired.read(directory/'result.json') if (directory/'result.json').exists() else None
        row = dict(job=job['job_id'], replica=job['replica'], start_id=job['start_id'],
                   repeat=job.get('repeat', 1), seed=job['seed'], pending=result is None, score=None)
        if result is not None and len(candidates) == 1:
            row['score'] = episode(candidates[0].parent, horizon)
            if result.get('outcome') not in ('horizon', 'defeat'):
                row['score'].update(valid=False, city_turns=None)
                row['score']['issues'].append('runner_forced_or_technical_ending')
        runs.append(row)
    pairs = []
    for start in plan['starts']:
        for repeat in range(1, plan.get('repeats', 1)+1):
            group = [r for r in runs if r['start_id'] == start['start_id'] and r['repeat'] == repeat]
            matched = False
            if len(group) == 2 and all(r['score'] is not None for r in group):
                contexts = [paired.read(folder/'jobs'/r['job']/'context.json') for r in group]
                fields = ('save_sha256', 'map_sha256', 'glyphs_sha256', 'bot_sha256',
                          'game_assets_sha256', 'dosbox_sha256', 'base_config_sha256', 'bot_seed', 'profile')
                matched = all(k in contexts[0] and contexts[0][k] == contexts[1].get(k) for k in fields)
                fingerprints = []
                for r in group:
                    p = next((folder/'jobs'/r['job']).glob('attempt/episodes/*/events.jsonl'))
                    evidence = [e.get('state_sha256') for e in map(json.loads, p.read_text().splitlines())
                                if e.get('type') == 'comparison_start_verified']
                    fingerprints.append(evidence)
                matched = bool(matched and len(fingerprints[0]) == len(fingerprints[1]) == 1
                               and fingerprints[0][0] and fingerprints[0] == fingerprints[1])
            valid = matched and all(r['score']['valid'] for r in group)
            a = next((r['score'] for r in group if r['replica'] == 'A'), None)
            b = next((r['score'] for r in group if r['replica'] == 'B'), None)
            guard = None
            if valid:
                guard = bool(b['survived_horizon'] >= a['survived_horizon'])
                for mark in ('100', str(horizon)):
                    ac = a['checkpoints'].get(mark, {});bc = b['checkpoints'].get(mark, {})
                    if ac.get('status') == bc.get('status') == 'observed':
                        guard &= all(bc['metrics'][k] >= .9*ac['metrics'][k] for k in ('population', 'techs'))
                    elif ac.get('status') != bc.get('status'):
                        guard &= bc.get('status') == 'observed'
            pairs.append(dict(start_id=start['start_id'], repeat=repeat, matched=matched, valid=valid,
                city_turn_delta_B_minus_A=b['city_turns']-a['city_turns'] if valid else None,
                safeguards_passed=guard))
    deltas = [p['city_turn_delta_B_minus_A'] for p in pairs if p['valid']]
    return dict(version=VERSION, horizon=horizon, runs=runs, pairs=pairs,
        valid_pairs=len(deltas), planned_pairs=len(pairs),
        median_city_turn_delta=statistics.median(deltas) if deltas else None,
        pilot_passed=bool(pairs and all(p['valid'] and p['safeguards_passed'] for p in pairs)
                          and deltas and all(d>0 for d in deltas)),
        limits='Exploratory paired pilot, not a statistical winner. Incomplete/technical pairs excluded; '
               'all planned attempts retained. Guardrails require no survival regression and no >10% '
               'population or technology-count regression at observed turns 100 and H.')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('comparison', type=Path)
    ap.add_argument('--horizon', type=int, default=200)
    args = ap.parse_args()
    report = comparison(args.comparison, args.horizon)
    paired.write(args.comparison/'gameplay-scorecard.json', report)
    print(json.dumps({k:v for k,v in report.items() if k != 'runs'}, indent=2))


if __name__ == '__main__':
    main()
