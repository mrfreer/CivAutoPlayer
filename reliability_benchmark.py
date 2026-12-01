"""Prepare fixed-save Standard A/A jobs or score an existing recorded episode."""
import argparse
from collections import Counter
import json
from pathlib import Path
import paired_comparison as paired
from reliability import Trace

ROOT = Path(__file__).resolve().parent
FROZEN_ENV = {key: '0' for key in ('CIV_PRODUCTION_REFLECTION', 'CIV_CAPITAL_GROWTH',
    'CIV_ESCORT_COORDINATION', 'CIV_ATTACK_ON_ARRIVAL', 'CIV_CAMPAIGN_TRACE',
    'CIV_HUT_SCREEN_AUDIT', 'CIVBOT_BACKGROUND_WINDOW')}
FROZEN_ENV['OPENBLAS_NUM_THREADS'] = '1'


def prepare(output, receipt, turns=100):
    starts = paired.read(receipt)['starts'][:4]
    if len(starts) != 4:
        raise ValueError('Four pre-founding starts required')
    for row in starts:
        save = Path(row['save'])
        if (row['native_turn'] not in (0, 1) or row['cities'] != 0
                or paired.digest(save) != row['save_sha256']
                or paired.digest(save.with_suffix('.MAP')) != row['map_sha256']):
            raise ValueError('Pre-founding receipt mismatch')
    plan = paired.prepare(output, [r['save'] for r in starts], turns=turns,
                          profile_a='standard', profile_b='standard')
    plan['reliability_environment'] = dict(FROZEN_ENV)
    plan['variants'] = {'A': 'aggressive_tribal_villages', 'B': 'aggressive_tribal_villages'}
    for job in plan['jobs']:
        job['variant'] = 'aggressive_tribal_villages'
    plan['reliability_protocol'] = dict(version=1, target=100, receipt=starts,
        acceptance='exact native horizon, verified start, no gaps, no intervention or control errors',
        note='A/A measures repeatability; identical saves do not guarantee identical UI timing.')
    paired.write(Path(output) / 'plan.json', plan)
    return plan


def score(episode, horizon=100):
    episode = Path(episode)
    summary = paired.read(episode / 'summary.json')
    trace = Trace()
    counts = Counter()
    checkpoints = {}
    clock = {}
    previous = None
    repeat_inputs = 0
    start_verified = False
    first = last = None
    observed_turns = set()
    clock_turns = []
    with (episode / 'events.jsonl').open(encoding='utf-8') as stream:
        for row in map(json.loads, stream):
            trace.observe(row)
            counts[row['type']] += 1
            if row['type'] == 'comparison_start_verified':
                start_verified = True
            if row['type'] == 'game_clock':
                clock = row
                clock_turns.append(row.get('elapsed_turns'))
                previous = None
            if row['type'] == 'input_sent':
                signature = (clock.get('native_turn'), row.get('purpose'), row.get('key'),
                             tuple(row.get('modifiers', [])))
                repeat_inputs += signature == previous
                previous = signature
            if row['type'] == 'observation' and row.get('periodic', True):
                state = row['observation']
                first = first or state
                last = state
                elapsed = state.get('clock', {}).get('elapsed_turns')
                observed_turns.add(elapsed)
                if elapsed in (0, 10, 50, 100):
                    checkpoints[str(elapsed)] = state['metrics']
    elapsed = clock.get('elapsed_turns')
    gaps = clock.get('skipped_native_turns')
    intervention = counts['focus_pause'] + counts['control_error']
    accepted = (start_verified and summary['reason'] == 'turn_limit' and elapsed == horizon
                and gaps == 0 and intervention == 0
                and summary.get('final_observation_at_boundary') is True
                and clock_turns == list(range(horizon+1))
                and observed_turns == set(range(horizon+1)))
    return dict(episode=str(episode), horizon=horizon, accepted=accepted,
        native_turns=elapsed, skipped_turns=gaps, verified_start=start_verified,
        stop_reason=summary['reason'], intervention_or_error_events=intervention,
        consecutive_keyboard_repeat_proxy=repeat_inputs,
        repeat_definition='Adjacent same key/modifiers/purpose in one native turn; menu navigation can legitimately repeat.',
        failed_action_rate=None,
        missing_observation_turns=sorted(set(range(horizon+1))-observed_turns),
        coverage='Production has semantic results; keyboard sends and UI changes are not verified gameplay actions. All-action failure rate unavailable.',
        diagnostics=trace.summary(), checkpoints={str(t): checkpoints.get(str(t)) for t in (0,10,50,100)},
        economic_delta={k: last['metrics'][k]-first['metrics'][k]
                        for k in ('gold','population','cities','techs')}
                       if first and last else None,
        wall_seconds=summary.get('wall_seconds'),
        seconds_per_native_turn=summary.get('wall_seconds',0)/elapsed if elapsed else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    prep = commands.add_parser('prepare')
    prep.add_argument('--output', type=Path, required=True)
    prep.add_argument('--receipt', type=Path, default=ROOT/'build/pre-founding-starts-latest.json')
    prep.add_argument('--turns', type=int, default=100)
    report = commands.add_parser('score')
    report.add_argument('episode', type=Path)
    report.add_argument('--horizon', type=int, default=100)
    args = parser.parse_args()
    result = prepare(args.output,args.receipt,args.turns) if args.command=='prepare' else score(args.episode,args.horizon)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
