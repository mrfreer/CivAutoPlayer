# Tribal-village priority pilot — October 26, 2026

The user clarified that “barbarian strongholds” meant tribal huts/villages, not enemy cities. No city-capture behavior was changed.

## Implemented behavior

The experimental `nearby_tribal_villages` variant gives existing scouts a preference for known, reachable villages within route cost 18 (roughly six ordinary land moves). Scouts share assignments, remember visual sightings across scrolling, and respect existing blocked routes. Recruitment, home defense, production, research and government rules are unchanged. Siege units, Settlers and boats are not newly assigned to villages.

Telemetry distinguishes a planned entry, a sent movement key, physical arrival, confirmed contact and associated outcomes. Resource changes are not automatically attributed to a hut; missing units are not automatically classified as combat deaths.

## Controlled ordinary-game pilot

Two unmodified starts, A/B and B/A execution order, Science personality in both arms, two concurrent workers. A used frontier-first routing; B used village preference. Every run completed exactly 60 native game ticks from counter 2 to 62. Both initial-state comparisons matched; runner exit codes were zero.

| Map | Arm | Native elapsed | Huts seen | Contacts | Final cities | Final techs | Known tiles* |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | A | 60 | 0 | 0 | 2 | 7 | 177 |
| 1 | B | 60 | 0 | 0 | 2 | 5 | 102 |
| 2 | B | 60 | 0 | 0 | 2 | 6 | 179 |
| 2 | A | 60 | 0 | 0 | 2 | 6 | 179 |

*Known tiles use the existing scouting summary's latest included observation; endpoint cities/technologies use the exact native boundary.

## Interpretation

No village was detected, no village priority order was issued, and no hut visit was confirmed in any run. The treatment therefore never activated. Differences in ordinary empire metrics cannot establish a village-policy benefit or harm. This pilot is inconclusive, not evidence of equivalence.

The audit found no detector match in 308 saved diagnostic frames. These frames are a limited sample, not a full recording; this does not prove that no huts existed or that the detector is correct. Two manually inspected read-only captures were a research popup and a transition; an additional map frame showed no obvious hut. No confirmed missed-hut example was found. A focused follow-up needs an ordinary saved position with a visually verified reachable hut, then matching control/treatment runs from that position.

The preference remains opt-in for comparisons; the stable desktop release and remote server were not promoted or changed. No uploads, ML training or long batch were started. The four pilot games have stopped.

## Validation and artifacts

- Full regression suite: 562 passed. After two additional native-endpoint metric tests, 29 targeted exploration/village tests passed.
- Saved-screen audit: 37/37 passed.
- Tested executable SHA and structural bytecode/source checks passed for all ten audited modules. The audited sources are preserved alongside the comparison.
- Trial root: `C:\Users\David\Downloads\CivAutoPlayer\comparisons\tribal-village-priority-20261027T032157Z`.
- Receipt: `build/tribal-village-priority-comparison-latest.json`.
- Audit: `build/tribal-village-trial-audit.json`.
- Launcher: `tools/run_tribal_village_comparison.py`.
