# Earlier first scout — October 26, 2026

## Bottleneck

Production and routine scout recruitment normally require two capital guards. The Militia volunteer path already permits leaving one guard in a quiet city, so dispatch depends on unit type and activation state. A full support budget can then prevent another scout being built; a wonder choice in that state is a symptom rather than sufficient evidence of an incorrect wonder priority.

## Focused trial rule

For the first land scout, a quiet city below size three in an empire with fewer than three cities can release its weakest spare unit while retaining a guard. No nearby enemy, disorder, or recent capture is allowed. After the first scout, normal guard requirements apply. Production can prioritize a cheap first scout after an up-to-date home guard and before optional second guards and expansion, while respecting support limits and other cities' existing scout builds. This does not cancel invested projects.

## Native controlled comparison

Two fresh Prince games were played for two opening turns and saved through Civilization's own menus. No save bytes or live memory were edited. Each map ran the current and trial policies for 100 turns with the same saved start, Science personality, bot seed, assets, initial OCR dictionary, roads policy, and exploration planner. Run order was reversed on the second map. Both pairs' live initial-state fingerprints match. Trials are local evaluation data, excluded from training and uploads.

All turn numbers below are relative to the common loaded start. A missing milestone means it was not observed during the window; it is not turn zero.

| Map | Policy | First scout order | Scout seen outside city | Second city | Tiles known at 50 | Tiles known at 100 | Cities at 100 | Outcome |
|---|---|---:|---:|---:|---:|---:|---:|---|
| map-01 | Current | not observed | not observed | 41 | 35 | 47 | 3 | horizon |
| map-01 | Trial | 19 | 20 | 42 | 136 | 378 | 3 | horizon |
| map-02 | Trial | 18 | 19 | 39 | 121 | 149 | 3 | horizon |
| map-02 | Current | not observed | not observed | 45 | 30 | 70 | 4 | horizon |

Two maps are a pilot, not a survival or victory-rate estimate. Matched starts do not guarantee identical subsequent game randomness. More terrain revealed can expose units to enemies; the scout benefit must be checked alongside expansion and survival in longer tests.

## Validation and evidence

524 regression tests passed before the native comparison; the final focused suite includes the additional dispatch/recall case. All 37 saved-screen checks passed. The frozen trial executable matches the tested city production, scout director, and bot sources. Exact starts, executable and asset hashes, event recordings, and pair fingerprints are retained under the comparison folder. No remote deployment occurred.

Final package validation: 528 tests passed; 37/37 saved screens passed; worker, manifest, ZIP, and frozen source checks passed. Local package version: 20261027T011144Z. The first-scout rule is enabled for ordinary games; only this rule's explicit old-control arm disables it. Other comparisons keep the current scout default in both arms.

The trial greatly increased discovery on both maps. Expansion was mixed: second-city timing was one turn later on map 1 and six turns earlier on map 2; at turn 100, cities were 3 versus 3 on map 1 and 3 versus 4 on map 2 (trial versus current). All four reached 100 turns without a technical stop. This justifies the requested scouting change as a pilot, with an explicit expansion tradeoff to monitor.
