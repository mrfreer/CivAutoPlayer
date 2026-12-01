"""Summarize the bounded fresh-start replication, including its failed stages."""
from pathlib import Path
from collections import Counter
import json
ROOT=Path(__file__).resolve().parents[1]
session=json.loads((ROOT/'build/fresh-two-city-session.json').read_text());root=Path(session['output']);assert session['phase']=='finished'
rows=[]
for path in sorted(root.glob('worker-*/trials/attempt-*/result.json')):
    result=json.loads(path.read_text());episode=next((path.parent/'episodes').glob('*/metadata.json')).parent
    summary=json.loads((episode/'summary.json').read_text());builds=Counter();peak_catapults=0;first_catapult=None;first_pair=None;first_settler=None;max_population=0;prompts=transitions=0;attacks=[];campaigns=[]
    for line in (episode/'events.jsonl').read_text().splitlines():
        e=json.loads(line)
        if e['type']=='action_result' and e.get('status')=='verified':builds[str(e.get('executed_action'))]+=1
        if e['type']=='emissary_prompt_input':prompts+=1;transitions+=e['prompt_advanced'] is True
        if e['type']=='campaign_attack_order':attacks.append(e)
        if e['type'] in ('campaign_planned','campaign_launched','campaign_withdrawal'):campaigns.append(e)
        if e['type']=='observation' and e.get('periodic',True) and e.get('observation'):
            o=e['observation'];tick=o.get('native_turn');cats=sum(u['type']=='Catapult' for u in o['units']);peak_catapults=max(peak_catapults,cats)
            max_population=max(max_population,o['metrics']['population'])
            if cats and first_catapult is None:first_catapult=tick
            if cats>=2 and first_pair is None:first_pair=tick
            if o['cities'] and any(u['type']=='Settlers' for u in o['units']) and first_settler is None:first_settler=tick
    row=dict(attempt=path.parent.name,episode=str(episode),reason=result['reason'],outcome=result['outcome'],turns=result['completed_turns'],
        max_cities=summary['max_cities'],max_population=max_population,observed_peak_catapults=peak_catapults,first_catapult_native=first_catapult,
        first_two_catapults_native=first_pair,first_post_foundation_settler_native=first_settler,verified_production_selections=dict(builds),
        attack_orders=len(attacks),attacks=attacks,campaign_events=campaigns,counts=summary['counts'],emissary_inputs=prompts,emissary_transitions=transitions)
    rows.append(row)
analysis=dict(session=str(root),finished=session['finished'],stop_reason=session['stop_reason'],attempts=rows,
    confirmed_captures=sum(r['distinct_enemy_cities_captured'] for r in session['game_progress']),
    observed_goal_reached=any(r['two_city_retention_goal'] for r in session['game_progress']),
    native_turns=sum(r['turns'] for r in rows),emissary_inputs=sum(r['emissary_inputs'] for r in rows),
    emissary_transitions=sum(r['emissary_transitions'] for r in rows),endings=dict(Counter(r['reason'] for r in rows)),
    limits='Four uncontrolled fresh maps, same personality; not a policy comparison. Production selections are not completed units. Cached unit counts are observational. No new fixes or tests were started during this analysis.')
(root/'RESULTS_ANALYSIS.json').write_text(json.dumps(analysis,indent=2));(ROOT/'build/fresh-two-city-results.json').write_text(json.dumps(analysis,indent=2))
table='\n'.join(f"| {i} | {r['turns']} | {r['max_cities']} | {r['observed_peak_catapults']} | {r['attack_orders']} | {r['reason']} |" for i,r in enumerate(rows,1))
text=f'''# Fresh-game two-city replication results — October 27, 2026

The four-attempt budget is exhausted and the test is stopped. It ran approximately two hours, ending before the three-hour deadline. **No enemy city capture was confirmed; the two-city objective was not reached.**

| Attempt | Native turns | Most cities | Peak observed Catapults | City attack orders | Ending |
| --- | ---: | ---: | ---: | ---: | --- |
{table}

Total: {analysis['native_turns']} completed native turns. Two confirmed defeats and two technical endings. The final attempt's episode says user_stop because the watchdog requested graceful shutdown; its supervised result correctly classifies it as watchdog_stall, not a voluntary user stop or defeat.

## What this adds to the Berlin evidence

The earlier Berlin capture had three cities and two consecutive Catapult attack orders before a decoded capture, followed by securing the city ten turns later. Reusing its personality and bot seed did not reproduce that situation across four fresh starts. World geography, opponents, economy and contact opportunities are uncontrolled; no causal conclusion about a changed strategy follows.

Three new attempts never grew beyond one city. Attempt 1 survived 400 turns with only one city; survival length alone did not produce an offensive economy. The third attempt reached five cities but recorded no campaign-planning or city-attack event before unit selection failed at turn 228. Its local counterattacks are not city captures.

Attempt 2 planned a campaign and brought one Catapult to a staging square, but its recorded army had no escort and remained in assembly. An escort was a missing launch prerequisite. Attempt 4 recorded one Catapult city-attack order and a treaty-break confirmation, then later hit the progress watchdog; no ownership transfer followed in the available record. These are distinct pipeline failures rather than four equivalent combat losses.

## Reliability evidence

The four games recorded {analysis['emissary_inputs']} emissary input records and {analysis['emissary_transitions']} verified prompt transitions, with no emissary-stall ending. That is useful broader evidence for the repaired invitation guard, though it is not a guarantee against every diplomacy failure. The remaining technical blockers were unit_selection_unstable and watchdog_stall.

## Recommended next investigation

Start with the five-city attempt's unit-selection failure, and inspect the last attack/idle scene in the watchdog attempt. Then trace why the five-city game did not assemble a city-taking force. Across the one-city games, examine the specific expansion constraints before adding aggression: a city-taking army needs a productive base, attackers, escorts, reachable targets and dependable unit control. The test does not justify enabling the failed donor-safety or learned-ranking rules, nor simply increasing aggression.

Raw records: `{root}`. Machine-readable report: `build/fresh-two-city-results.json`. Initial protocol and Berlin extraction remain in `FRESH_TWO_CITY_TEST_20261027.md` and `build/berlin-capture-playbook.json`.
'''
(ROOT/'FRESH_TWO_CITY_RESULTS_20261027.md').write_text(text,encoding='utf-8')
print(json.dumps({k:v for k,v in analysis.items() if k not in ('attempts',)},indent=2))
print(json.dumps([{k:r[k] for k in ('attempt','observed_peak_catapults','first_catapult_native','first_two_catapults_native','verified_production_selections','attack_orders')} for r in rows],indent=2))
