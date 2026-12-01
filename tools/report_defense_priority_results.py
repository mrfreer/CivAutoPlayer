"""Summarize the completed pilot without treating a technical stop as defeat."""
from pathlib import Path
from collections import Counter
import json,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import defense_trial
receipt=json.loads((ROOT/'build/defense-priority-comparison-latest.json').read_text());root=Path(receipt['output']);assert receipt['phase']=='finished'
rows=[];decisions=[]
for mapfolder in sorted(root.glob('map-*')):
    report=json.loads((mapfolder/'comparison-report.json').read_text())
    for pair in report['pairs']:
        for replica in pair['replicas']:
            job=mapfolder/'jobs'/('start-01-'+replica['replica'])
            result=json.loads((job/'result.json').read_text())
            eventpath=next((job/'attempt/episodes').glob('*/events.jsonl'))
            events=[json.loads(line) for line in eventpath.read_text().splitlines()]
            observations={e['observation']['clock']['elapsed_turns']:e['observation'] for e in events if e['type']=='observation' and e.get('periodic',True) and (e.get('observation') or {}).get('clock')}
            names={tuple((c['id'],c['x'],c['y'])):c['name'] for o in observations.values() for c in o['cities']}
            choices=[e for e in events if e['type']=='learned_reinforcement_choice' and e['changed']]
            for e in choices:
                decisions.append(dict(pair=mapfolder.name,arm=replica['replica'],elapsed=e['elapsed_turns'],origin=e['origin'],
                    baseline=names.get(tuple(e['baseline_target']),str(e['baseline_target'])),selected=names.get(tuple(e['selected_target']),str(e['selected_target'])),
                    candidates=e['candidates']))
            losses=[]
            for line in (job/'attempt/bot.log').read_text(encoding='utf-8',errors='replace').splitlines():
                if 'CHRONICLE' in line and ': LOST ' in line:losses.append(line)
            rows.append(dict(pair=mapfolder.name,arm=replica['replica'],comparable_pair=pair['comparable'],starts_match=pair['initial_states_match'],
                reason=result['reason'],turns=replica['turns'],metrics=replica['final'],defense=replica['learned_defense'],
                logged_city_losses=losses,common_8_turn_metrics=observations[8]['metrics'] if 8 in observations else None))
result=dict(scope='Two pairs from one prepared position; not independent random maps.',rows=rows,changed_choices=decisions,
    endings=dict(Counter(r['reason'] for r in rows)),complete_pairs=sum(p['comparable'] for report in receipt['reports'] for p in report['pairs']),
    interpretation='The model demonstrably changed routes. The one complete pair favored control; the other pair was interrupted by an emissary stall. No evidence supports promotion of learned priority from this pilot.',
    hypothesis='Recipient danger is not the marginal benefit of a reinforcement. Donor future danger, travel time, hostile strength, and city destruction are missing from this priority decision; their contribution remains to be tested.')
(root/'RESULTS_ANALYSIS.json').write_text(json.dumps(result,indent=2));(ROOT/'build/defense-priority-results.json').write_text(json.dumps(result,indent=2))
table='\n'.join(f"| {r['pair']} | {r['arm']} | {r['turns']} | {r['reason']} | {r['metrics']['cities']} | {r['metrics']['population']} | {r['metrics']['gold']} | {r['defense']['changed_choices']} | {r['defense']['reinforcement_arrivals']} |" for r in rows)
choice_table='\n'.join(f"| {r['pair']} | {r['elapsed']} | {r['baseline']} | {r['selected']} |" for r in decisions)
loss_lines='\n'.join('- '+r['pair']+' '+r['arm']+': '+line for r in rows for line in r['logged_city_losses'])
text=f'''# Learned reinforcement-priority results — October 27, 2026

The four local trial games are finished. Both A/B pairs had matching initial state fingerprints. Three runs reached the exact 20-native-tick horizon; one B run stopped technically at tick 8 (`emissary_stalled`). Only one pair is comparable through the full horizon. No stable bot package or server policy has been promoted.

## Results

A is existing empty-first, nearest-first routing. B preserves eligibility and empty-first priority, then ranks by the frozen learned capture-risk score.

| Pair | Arm | Elapsed ticks | Ending | Cities | Population | Gold | Choices changed by ML | Reinforcement arrivals |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
{table}

For the complete pair (`map-02`), A retained eight cities, population 39 and gold 126; B retained seven cities, population 31 and gold 35. Both recorded five reinforcement arrivals and sixteen technologies. One start, two paired bot seeds, and a single fully completed pair cannot establish statistical superiority or a general effect. It is nevertheless a negative pilot for promoting this specific rule. The incomplete pair's final states are at different horizons and must not be compared as a fair 20-turn outcome.

## The treatment actually activated

The B runs made four choices different from current ordering, two in each run. These are routing decision records, not four independent reinforcements. Logs confirm the prepared Phalanx departed Coventry for Birmingham under B, instead of London under A; reinforcement arrivals were also recorded.

| Pair | Elapsed tick | Existing choice | Learned choice |
| --- | ---: | --- | --- |
{choice_table}

Coventry was captured in both B runs (at elapsed 7 and 9). This is consistent with a donor-safety weakness, but does not establish that the changed destination alone caused those losses. Other combat, production, support and routing outcomes also differ after the policies diverge. The late loss logs list only one observed Phalanx in Coventry; earlier static donor minimums are not a forward-looking safety guarantee.

## What we learned

1. **The ML-to-action connection works.** The trained model genuinely affects a game decision; this is beyond shadow scoring.
2. **A danger predictor is not a reinforcement-benefit predictor.** The most endangered recipient might be too far away, unsavable by one Phalanx, or a worse use of the unit than retaining it at the donor. The model was trained on observational capture labels, not causal outcomes of alternative moves.
3. **Static garrison counts are insufficient.** Preserve the existing minimums, then test a forward-looking donor veto using approaching enemy strength and likely travel time. Do not infer a validated causal benefit by merely rescoring hypothetical added/removed defenders.
4. **Destruction matters.** The logs include razed cities while the current ML target covers ownership captures and censors destruction. Broader verified city-loss labels are needed before calling it a complete city-survival model.
5. **The emissary blocker still damages experiments.** Its tick-8 technical stop invalidated one full-horizon pair. It is not a gameplay defeat.

Next recommendation: repair the emissary stall before a larger comparison, then test one explicit donor-safety change while retaining current recipient ordering. Keep the present ML priority opt-in. Add verified destruction labels as a separate model revision with frozen holdouts. No extra games, retraining or automatic deployment were started for this analysis.

## City-loss evidence

The following are chronicle messages decoded from game ownership/disappearance information, not independent video adjudication. Asterisks in unit descriptions indicate cached identity evidence; suspected upkeep-loss messages are not confirmed causes.

{loss_lines}

Full machine-readable analysis: `{root/'RESULTS_ANALYSIS.json'}`. Build/source audit, frozen model, start preparation, protocols and per-game records remain in the trial folder. See `LEARNED_DEFENSE_PRIORITY_TEST_20261027.md` for launch details.
'''
(ROOT/'LEARNED_DEFENSE_PRIORITY_RESULTS_20261027.md').write_text(text,encoding='utf-8')
print(json.dumps(dict(endings=result['endings'],comparable_pairs=result['complete_pairs'],changed_choices=len(decisions),rows=[{k:r[k] for k in ('pair','arm','turns','reason','metrics')} for r in rows]),indent=2))
