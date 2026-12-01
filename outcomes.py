"""Conservative episode labels, separate from process exit reasons."""
import argparse
import json
import turn_accounting
from pathlib import Path
from datetime import datetime, timezone


def classify(metadata, summary, annotation=None):
    if annotation and annotation.get('source') == 'human' and annotation.get('evidence', '').strip():
        if annotation.get('outcome') in ('confirmed_defeat', 'confirmed_victory'):
            return {**annotation, 'version': 1}
    reason = summary.get('reason')
    evidence = summary.get('defeat_evidence') or {}
    if (reason == 'defeat' and evidence.get('kind') == 'archaeology_epilogue'
            and evidence.get('interpretation_source') == 'user_confirmed_scene_meaning'
            and evidence.get('observations', 0) >= 2 and evidence.get('artwork_agreement', 0) >= .96):
        return dict(version=1, outcome='confirmed_defeat', source='visual_scene', evidence=evidence)
    if (reason == 'defeat' and evidence.get('kind') == 'repeated_memory_elimination'
            and evidence.get('observations', 0) >= 2 and evidence.get('cities') == 0
            and evidence.get('units') == 0):
        return dict(version=1, outcome='confirmed_defeat', source='memory', evidence=evidence)
    limit = metadata.get('turn_limit')
    if (reason == 'turn_limit' and isinstance(limit, int) and limit > 0
            and summary.get('completed_turns', 0) >= limit):
        if metadata.get('turn_accounting')==turn_accounting.VERSION:
            clock=summary.get('game_clock') or {}
            exact=clock.get('elapsed_turns')==summary.get('completed_turns')==limit
            return dict(version=1,outcome='survived_horizon' if exact else 'technical_failure',
                source='native_game_counter',evidence=dict(turn_limit=limit,exact=exact,clock=clock))
        return dict(version=1, outcome='survived_horizon', source='turn_counter',
                    evidence={'turn_limit': limit})
    if reason == 'user_stop':
        label = 'interrupted'
    elif not reason:
        label = 'unfinished'
    elif reason in ('defeat', 'game_exited', 'unknown_stop'):
        label = 'unknown'
    else:
        label = 'technical_failure'
    return dict(version=1, outcome=label, source='process_reason', evidence={'reason': reason})


def annotate(directory, outcome, evidence):
    directory = Path(directory)
    metadata = json.loads((directory / 'metadata.json').read_text(encoding='utf-8'))
    if outcome not in ('confirmed_defeat', 'confirmed_victory') or not evidence.strip():
        raise ValueError('A confirmed label requires human evidence.')
    target = directory / 'outcome.json'
    if target.exists():
        raise ValueError('An annotation already exists; review it before changing it.')
    row = dict(version=1, run_id=metadata['run_id'], outcome=outcome, source='human',
               evidence=evidence.strip(), recorded_at=datetime.now(timezone.utc).isoformat())
    target.write_text(json.dumps(row, indent=2), encoding='utf-8')
    return row


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('episode', type=Path)
    ap.add_argument('--outcome', required=True, choices=['confirmed_defeat', 'confirmed_victory'])
    ap.add_argument('--evidence', required=True, help='What a person actually observed; not a model guess')
    args = ap.parse_args()
    print(json.dumps(annotate(args.episode, args.outcome, args.evidence), indent=2))
