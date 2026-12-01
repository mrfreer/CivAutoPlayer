"""Repeatable decision comparison; does not simulate a Civilization game."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import production


def main():
    base = dict(defenders=2, modern=2, n_cities=5, settlers=3, size=4,
                capital=False, disorder=False, coastal=False, threatened=False,
                supported=2, cap=5, dedicated_defenders=2, counterattackers=1,
                free_sites=0, bot_profile='science', stored_shields=0)
    cases = [
        ('slow_research_city', {}, {'University': 40, 'Granary': 15}),
        ('very_slow_research_city', {}, {'University': 60, 'Granary': 15}),
        ('productive_city', {}, {'University': 20, 'Granary': 8}),
        ('no_short_project', {}, {'University': 40, 'Granary': 20}),
        ('invested_project', {'stored_shields': 20}, {'University': 40, 'Granary': 15}),
        ('missing_guard', {'defenders': 0}, {'University': 40, 'Granary': 15}),
        ('riot', {'disorder': True}, {'University': 40, 'Granary': 15}),
        ('early_expansion', {'n_cities': 2, 'settlers': 0, 'free_sites': 5},
         {'University': 40, 'Granary': 15}),
        ('unreadable_eta', {}, {}),
    ]
    rows = []
    for name, changes, turns in cases:
        city = {**base, **changes, 'build_turns': turns}
        options = ['Phalanx', 'Settlers', 'Temple', 'University', 'Granary']
        control = production.choose_by_rules(options, {**city, 'construction_budget': False})
        trace = {}
        candidate = production.choose_by_rules(options, city, trace)
        rows.append(dict(case=name, control=control, candidate=candidate,
                         control_eta=turns.get(control), candidate_eta=turns.get(candidate),
                         changed=control != candidate, rule=trace['winning_rule']))
    report = dict(kind='synthetic_decision_comparison', cases=rows,
                  changed=sum(row['changed'] for row in rows),
                  limitations=['ETAs are scenario inputs; no completed games.',
                               'Earlier building completion does not establish higher score or win rate.',
                               'Research is delayed when a University is deferred.'])
    target = ROOT / 'test-reports/construction-budget-comparison.json'
    target.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
