"""Report completed native Monarchy trials, including whether timing differed."""
from pathlib import Path
from collections import Counter
import json,sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import monarchy_trial,calendar_comparison

receipt=json.loads((ROOT/'build/monarchy-affordability-comparison-latest.json').read_text())
folder=Path(receipt['output']);rows=[];pairs=[]
for trial in sorted(folder.glob('map-*')):
    report=json.loads((trial/'comparison-report.json').read_text())
    assert report['complete'] and report['all_starts_matched']
    for pair in report['pairs']:
        assert pair['comparable']
        common=min(r['turns'] for r in pair['replicas'])
        pair_rows=[];event_arms={}
        for r in pair['replicas']:
            job=trial/'jobs'/('start-01-'+r['replica']);events=[]
            for path in job.glob('attempt/episodes/*/events.jsonl'):
                events.extend(json.loads(line) for line in path.read_text().splitlines())
            event_arms[r['replica']]=events
            readiness=[e for e in events if e['type']=='monarchy_readiness']
            reasons=Counter(reason for e in readiness for city in e['cities'] for reason in city['reasons'])
            summary=monarchy_trial.summarize(events,100)
            observations={e['turn']:e['observation'] for e in events
                if e['type']=='observation' and e.get('periodic',True)}
            before=observations.get(summary.get('monarchy_known_turn'),{})
            row=dict(map=trial.name,arm=r['replica'],variant=r['variant'],outcome=r['outcome'],turns=r['turns'],
                summary=summary,common_horizon_summary=monarchy_trial.summarize(events,common),
                economy_when_monarchy_became_known=before.get('metrics'),
                turn50_before_expected_intervention=observations.get(50,{}).get('metrics'),
                readiness_reason_counts=dict(reasons),
                first_decision=readiness[0] if readiness else None,
                policy_deferral_turns=len({e['turn'] for e in readiness if not e['allowed']}),
                first_allowed_decision=next((e for e in readiness if e['allowed']),None))
            rows.append(row);pair_rows.append(row)
        arms={r['arm']:r for r in pair_rows}
        a,b=arms['A']['summary'],arms['B']['summary']
        timing_differs=a['monarchy_turn']!=b['monarchy_turn']
        pairs.append(dict(map=trial.name,matched=True,common_horizon=common,
            adoption_timing_differs=timing_differs,
            known_turns={arm:arms[arm]['summary']['monarchy_known_turn'] for arm in ('A','B')},
            adoption_turns={arm:arms[arm]['summary']['monarchy_turn'] for arm in ('A','B')}))
        pairs[-1]['policy_deferral_turns']={arm:arms[arm]['policy_deferral_turns'] for arm in ('A','B')}
        pairs[-1]['same_calendar']=calendar_comparison.compare(event_arms['A'],event_arms['B'])
        pairs[-1]['before_monarchy']=calendar_comparison.before_monarchy(event_arms['A'],event_arms['B'])
result=dict(output=str(folder),pairs=pairs,rows=rows,local_only=True,training_allowed=False,
    limitations='Two maps, one pair per map. Same starts/profile/research priority/scouts; subsequent game randomness can differ. If both policies switch immediately, that pair is not evidence for waiting. Stored-resource deltas and unit appearances are proxies, not complete yields or confirmed production/loss causes.')
(ROOT/'build/monarchy-affordability-results.json').write_text(json.dumps(result,indent=2))
def fmt(v):return 'not observed' if v is None else str(v)
text="""# Monarchy timing experiment — October 26, 2026

## Question and fixed protocol

Compare the existing immediate switch with a conservative affordability gate. Two ordinary Prince saves, each after two opening turns, are copied unchanged to both arms. Both use the Science profile, identical research priorities, the early-scout rule, roads, executable, initial OCR dictionary, and bot seed. Run order is AB on one map and BA on the other. Each game has a budget of 100 bot-observed turns from load; actual calendar time is also aligned below. Live initial-state fingerprints match within both pairs. Records stay local and are evaluation data, excluded from training.

The trial does not change ordinary-game Monarchy behavior. Its delayed rule is selected only by `monarchy_affordability` comparison contexts.

## Trial rule and limits

Use two stable adjacent-turn observations from seven recent turns to estimate each city's food surplus and shield accumulation. Changes of population/home roster invalidate samples; shield-production changes and resets are excluded. Require at least one food and one shield remaining after estimated extra support. Require a complete decoded unit roster and no nearby enemies or disorder. No hypothetical tile-output gains are credited. There is no forced switch at an arbitrary maximum delay.

Extra food is estimated as one per supported Settler. Shield support conservatively counts all non-exempt home units, including Settlers, with the Despotism population allowance removed. These are deliberately conservative estimates, not a full worked-tile economy simulator. The rule may wait too long even when Monarchy would improve output.

## Results

All turn numbers below are since the common loaded save, not the original beginning of the game.

| Map | Policy | Monarchy known | Monarchy observed | Observed Anarchy turns | Cities | Population | Technologies gained | Newly observed Settlers | Suspected upkeep losses | Outcome |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
"""
for r in rows:
    s=r['summary']
    values=[r['map'],'Immediate' if r['arm']=='A' else 'Affordability gate',
        fmt(s['monarchy_known_turn']),fmt(s['monarchy_turn']),s['anarchy_turns'],
        s['cities_final'],s['population_final'],s['technology_gain'],s['newly_observed_settlers'],
        s['suspected_upkeep_losses'],r['outcome']]
    text+='| '+' | '.join(map(str,values))+' |\n'
text+='\n## Observed timing and deliberate waiting\n\n'
for pair in pairs:
    text+=f"- {pair['map']}: knowledge turns {pair['known_turns']}; adoption turns {pair['adoption_turns']}; turns deliberately deferred by policy {pair['policy_deferral_turns']}. Different adoption turns alone do not prove policy-driven delay.\n"
text+='\n## Same native calendar year\n\n| Map | Shared year | Policy | Bot counter | Cities | Population | Technologies | Gold |\n|---|---:|---|---:|---:|---:|---:|---:|\n'
for pair in pairs:
    aligned=pair['same_calendar']
    if not aligned['comparable']:continue
    for arm,row in aligned['arms'].items():
        m=row['metrics'];year=aligned['year']
        values=[pair['map'],str(abs(year))+(' BC' if year<0 else ' AD'),arm,row['bot_turn'],m.get('cities'),m.get('population'),m.get('techs'),m.get('gold')]
        text+='| '+' | '.join(map(str,values))+' |\n'
text+="""
## Interpretation limits

The bot counter can skip or repeat native calendar years. The same-calendar table compares the latest exact year observed in both arms within their budgets; the unaligned end totals above are secondary. Anarchy counts are observed states, not a guarantee that every transition turn was captured.

Final results at unequal survival horizons must not be treated as equal-duration comparisons; common-horizon summaries are included in the JSON. An absence of Monarchy means no adoption was observed during the window. Technology gains include discoveries from huts and other sources, not only research. Newly observed Settlers are an appearance-based proxy, and suspected upkeep losses are explicitly unconfirmed. Food-stock declines at stable population are not proof of starvation; population decreases can also be caused by producing Settlers. Summed shield increments omit completion resets and are not total industrial production.

The JSON includes the economy when Monarchy became available and the turn-50 checkpoint. Differences already present before either government intervention cannot be attributed to revolution timing. Game randomness and UI timing can produce different trajectories even with matching initial state fingerprints and bot seeds.

The original government rules are documented in the [Civilization manual](https://www.civfanatics.com/content/civ1/manual/civ1_man.htm). These pilot results do not establish a general best turn for revolution or a victory-rate improvement.

Detailed decisions, per-city readiness reasons, matched-start evidence, source/asset/executable hashes, and raw events remain in the comparison folder. The protocol was saved before the runs. No remote deployment or upload was performed.
"""
(ROOT/'MONARCHY_AFFORDABILITY_20261026.md').write_text(text,encoding='utf-8')
print(json.dumps(dict(pairs=pairs,rows=rows),indent=2))
