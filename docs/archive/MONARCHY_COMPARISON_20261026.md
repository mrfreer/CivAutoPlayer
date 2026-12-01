# Monarchy experiments — October 26, 2026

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
| map-01 | 1960 BC | Immediate | 3 | 11 | 10 | 87 |
| map-01 | 1960 BC | 15-turn wait | 3 | 12 | 10 | 137 |
| map-02 | 1980 BC | Immediate | 3 | 12 | 13 | 53 |
| map-02 | 1980 BC | 15-turn wait | 2 | 10 | 13 | 2 |

Same-year differences, delayed minus immediate:

- map-01: cities +0, population +1, technologies known +0, gold +50.
- map-02: cities -1, population -2, technologies known +0, gold -51.

## Practical limits and next step

This pilot does not support adopting a blanket 15-turn delay. Known technology counts were tied at both matched final snapshots. The small population advantage on one map and the expansion/population disadvantage on the other warrant replication, not a universal timing rule.

Ordinary-game Monarchy behavior remains unchanged; both alternatives are opt-in comparison variants. A larger replicated study should use native calendar/turn accounting and preferably save near the first revolution opportunity to reduce pre-intervention drift. Army-heavy profiles and poorer city economies still need separate tests.

Technology gains can include huts or exchanges. Newly observed Settlers are a proxy for production, and suspected upkeep losses are heuristic, not confirmed causes. Stored food/shield changes are not gross yields; production resets and population changes complicate comparisons. Anarchy counts are observed states and may miss a transition between regular observations.

The original government mechanics are documented in the [Civilization manual](https://www.civfanatics.com/content/civ1/manual/civ1_man.htm). More growth or more cities alone does not establish overall strategic superiority.

## Evidence

- [Affordability experiment](C:\Users\David\Downloads\CivAutoPlayer\MONARCHY_AFFORDABILITY_20261026.md)
- [Explicit 15-turn experiment](C:\Users\David\Downloads\CivAutoPlayer\MONARCHY_DELAY_15_20261026.md)
- Raw comparison plans, initial-state proofs, fixed inputs, events and binary/source hashes are retained under each comparison folder named in `build/monarchy-experiments-audit.json`.
- The 538-test regression suite passed for the timing trial; the three added calendar-alignment checks passed separately. Both trial binaries passed 37/37 saved-screen checks and frozen-source audits.

No remote deployment or telemetry upload was performed. No ordinary Monarchy-policy change was adopted from this pilot.
