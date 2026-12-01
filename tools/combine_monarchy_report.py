"""Summarize both experiments using exact shared native calendar snapshots."""
from pathlib import Path
import json

ROOT=Path(__file__).resolve().parents[1]
def load(name):return json.loads((ROOT/'build'/name).read_text())
afford=load('monarchy-affordability-results.json')
delay=load('monarchy-delay-15-results.json')
audits={}
for prefix in ('monarchy-affordability','monarchy-delay-15'):
    receipt=load(prefix+'-comparison-latest.json')
    assert receipt['complete'] and receipt['all_starts_matched'] and receipt['exit_codes']==[0,0]
    root=Path(receipt['output']);events=[];jobs=[]
    for path in root.glob('map-*/jobs/*/result.json'):
        r=json.loads(path.read_text())
        assert r['reason']=='turn_limit' and r['completed_turns']==100
        jobs.append(str(path.parent))
        for recording in path.parent.glob('attempt/episodes/*/events.jsonl'):
            rows=[json.loads(line) for line in recording.read_text().splitlines()]
            staffing=[e for e in rows if e['type']=='exploration_staffing_policy']
            assert len(staffing)==1 and staffing[0]['first_scout_priority'] is True
        events+=jobs[-1:]
    assert len(jobs)==4
    audits[prefix]=dict(games=4,all_budgets_reached=True,shared_early_scout_policy=True,
        executable_sha256=receipt['bot_sha256'],output=str(root))
first_source=load('monarchy-trial-frozen-source-audit.json')
second_source=load('monarchy-delay-15-frozen-source-audit.json')
assert first_source['passed'] and second_source['passed']
assert first_source['source_sha256']['strategy.py']==second_source['source_sha256']['strategy.py']
audit=dict(experiments=audits,total_games=8,research_priorities_unchanged=True,
    initial_states_matched=True,local_only=True,training_allowed=False,
    ordinary_monarchy_policy_changed=False)
(ROOT/'build/monarchy-experiments-audit.json').write_text(json.dumps(audit,indent=2))

text="""# Monarchy experiments — October 26, 2026

Eight local native games completed across two experiments. Each experiment used two identical-start pairs, the Science profile, the early-scout rule, identical research priorities/assets/seeds, and counterbalanced AB/BA execution order. Each run reached its budget of 100 bot-observed turns. Every pair's live initial-state fingerprint matched. No game files or live RAM were edited to engineer these starts. Results are evaluation data, excluded from training and uploads.

## What we learned about the experimental design

The bot counter does not always equal elapsed game turns: native calendar observations sometimes skip or repeat years. End totals at the same bot counter can therefore represent different elapsed game time. The primary table below aligns each pair at the latest exact native calendar year observed in both arms. This corrects the analysis, not the controller's underlying turn accounting.

Matching initial conditions and bot seeds also did not guarantee identical subsequent trajectories. City/population differences sometimes existed before Monarchy was available. Such differences cannot be credited to revolution timing. Two maps per experiment are a pilot, not a reliable victory-rate estimate.

## Experiment 1: switch when conservatively affordable

The alternative requires stable observed food and shield margins after estimated extra support, no nearby enemy/disorder, and a complete decoded unit roster. Potential tile-output gains are credited as zero. The baseline switches immediately when Monarchy becomes available.

The alternative deliberately waited zero turns on map 1 and one turn on map 2. Both cities were otherwise sufficiently productive under the conservative check. This experiment provides almost no contrast between early and substantially later revolution; its final outcome differences do not establish a benefit from waiting.

## Experiment 2: an explicit timing contrast

The alternative waits 15 bot-observed turns from its first revolution opportunity, while the baseline follows the immediate-switch rule. Affordability diagnostics do not gate this contrast. Fifteen turns is an experimental interval, not a recommended optimal delay. Both delayed runs actually exercised the waiting rule.

Primary results at an identical native calendar year within each pair:

| Map | Shared year | Policy | Cities | Population | Technologies known | Gold |
|---|---:|---|---:|---:|---:|---:|
"""
differences=[]
for pair in delay['pairs']:
    aligned=pair['same_calendar'];assert aligned['comparable']
    year=aligned['year'];label=f"{abs(year)} {'BC' if year<0 else 'AD'}"
    for arm,row in aligned['arms'].items():
        m=row['metrics']
        values=[pair['map'],label,'Immediate' if arm=='A' else '15-turn wait',
            m['cities'],m['population'],m['techs'],m['gold']]
        text+='| '+' | '.join(map(str,values))+' |\n'
    a=aligned['arms']['A']['metrics'];b=aligned['arms']['B']['metrics']
    differences.append(dict(map=pair['map'],year=year,
        delay_minus_immediate={k:b[k]-a[k] for k in ('cities','population','techs','gold')}))
text+='\nSame-year differences, delayed minus immediate:\n\n'
for d in differences:
    m=d['delay_minus_immediate']
    text+=f"- {d['map']}: cities {m['cities']:+d}, population {m['population']:+d}, technologies known {m['techs']:+d}, gold {m['gold']:+d}.\n"
text+="""
## Practical limits and next step

This pilot does not support adopting a blanket 15-turn delay. Known technology counts were tied at both matched final snapshots. The small population advantage on one map and the expansion/population disadvantage on the other warrant replication, not a universal timing rule.

Ordinary-game Monarchy behavior remains unchanged; both alternatives are opt-in comparison variants. A larger replicated study should use native calendar/turn accounting and preferably save near the first revolution opportunity to reduce pre-intervention drift. Army-heavy profiles and poorer city economies still need separate tests.

Technology gains can include huts or exchanges. Newly observed Settlers are a proxy for production, and suspected upkeep losses are heuristic, not confirmed causes. Stored food/shield changes are not gross yields; production resets and population changes complicate comparisons. Anarchy counts are observed states and may miss a transition between regular observations.

The original government mechanics are documented in the [Civilization manual](https://www.civfanatics.com/content/civ1/manual/civ1_man.htm). More growth or more cities alone does not establish overall strategic superiority.

## Evidence

- [Affordability experiment](MONARCHY_AFFORDABILITY_20261026.md)
- [Explicit 15-turn experiment](MONARCHY_DELAY_15_20261026.md)
- Raw comparison plans, initial-state proofs, fixed inputs, events and binary/source hashes are retained under each comparison folder named in `build/monarchy-experiments-audit.json`.
- The 538-test regression suite passed for the timing trial; the three added calendar-alignment checks passed separately. Both trial binaries passed 37/37 saved-screen checks and frozen-source audits.

No remote deployment or telemetry upload was performed. No ordinary Monarchy-policy change was adopted from this pilot.
"""
text=text.replace('](MONARCHY_AFFORDABILITY_20261026.md)',']('+str(ROOT/'MONARCHY_AFFORDABILITY_20261026.md')+')').replace('](MONARCHY_DELAY_15_20261026.md)',']('+str(ROOT/'MONARCHY_DELAY_15_20261026.md')+')')
(ROOT/'MONARCHY_COMPARISON_20261026.md').write_text(text,encoding='utf-8')
(ROOT/'build/monarchy-experiments-summary.json').write_text(json.dumps(dict(audit=audit,differences=differences),indent=2))
print(json.dumps(dict(audit=audit,differences=differences),indent=2))
