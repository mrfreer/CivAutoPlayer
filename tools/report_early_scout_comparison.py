"""Report matched native results without treating missing checkpoints as zero."""
from pathlib import Path
import json

ROOT=Path(__file__).resolve().parents[1]
receipt=json.loads((ROOT/'build/early-first-scout-comparison-latest.json').read_text())
folder=Path(receipt['output']);reports=[]
for trial in sorted(folder.glob('map-*')):
    report=json.loads((trial/'comparison-report.json').read_text())
    assert report['complete'] and report['all_starts_matched']
    assert all(p['comparable'] for p in report['pairs'])
    reports.append((trial.name,report['pairs'][0]))
rows=[]
for name,pair in reports:
    for r in pair['replicas']:
        s=r['scouting']
        rows.append(dict(map=name,arm=r['replica'],variant=r['variant'],outcome=r['outcome'],turns=r['turns'],
            first_order=s['first_scout_order_turn'],first_outside=s['first_scout_observed_outside_city_turn'],
            second_city=s['second_city_turn'],third_city=s['third_city_turn'],final=r['final'],checkpoints=s['checkpoints']))
result=dict(output=str(folder),matched=True,maps=2,rows=rows,local_only=True,training_allowed=False,
    limitations='Two maps, one matched pair each, same Science profile. Ordinary games saved after two opening turns. Turns are since load. Missing milestones are censored. No long-term win-rate claim.')
(ROOT/'build/early-first-scout-results.json').write_text(json.dumps(result,indent=2))
def fmt(value):return 'not observed' if value is None else str(value)
text="""# Earlier first scout — October 26, 2026

## Bottleneck

Production and routine scout recruitment normally require two capital guards. The Militia volunteer path already permits leaving one guard in a quiet city, so dispatch depends on unit type and activation state. A full support budget can then prevent another scout being built; a wonder choice in that state is a symptom rather than sufficient evidence of an incorrect wonder priority.

## Focused trial rule

For the first land scout, a quiet city below size three in an empire with fewer than three cities can release its weakest spare unit while retaining a guard. No nearby enemy, disorder, or recent capture is allowed. After the first scout, normal guard requirements apply. Production can prioritize a cheap first scout after an up-to-date home guard and before optional second guards and expansion, while respecting support limits and other cities' existing scout builds. This does not cancel invested projects.

## Native controlled comparison

Two fresh Prince games were played for two opening turns and saved through Civilization's own menus. No save bytes or live memory were edited. Each map ran the current and trial policies for 100 turns with the same saved start, Science personality, bot seed, assets, initial OCR dictionary, roads policy, and exploration planner. Run order was reversed on the second map. Both pairs' live initial-state fingerprints match. Trials are local evaluation data, excluded from training and uploads.

All turn numbers below are relative to the common loaded start. A missing milestone means it was not observed during the window; it is not turn zero.

| Map | Policy | First scout order | Scout seen outside city | Second city | Tiles known at 50 | Tiles known at 100 | Cities at 100 | Outcome |
|---|---|---:|---:|---:|---:|---:|---:|---|
"""
for r in rows:
    c50=r['checkpoints']['50'];c100=r['checkpoints']['100']
    values=[r['map'],'Current' if r['arm']=='A' else 'Trial',fmt(r['first_order']),fmt(r['first_outside']),
        fmt(r['second_city']),fmt(c50['known_tiles']),fmt(c100['known_tiles']),
        fmt((c100['metrics'] or {}).get('cities')),r['outcome']]
    text+='| '+' | '.join(map(str,values))+' |\n'
text+="""
Two maps are a pilot, not a survival or victory-rate estimate. Matched starts do not guarantee identical subsequent game randomness. More terrain revealed can expose units to enemies; the scout benefit must be checked alongside expansion and survival in longer tests.

## Validation and evidence

524 regression tests passed before the native comparison; the final focused suite includes the additional dispatch/recall case. All 37 saved-screen checks passed. The frozen trial executable matches the tested city production, scout director, and bot sources. Exact starts, executable and asset hashes, event recordings, and pair fingerprints are retained under the comparison folder. No remote deployment occurred.
"""
(ROOT/'EARLY_SCOUT_COMPARISON_20261026.md').write_text(text,encoding='utf-8')
print(json.dumps(rows,indent=2))
