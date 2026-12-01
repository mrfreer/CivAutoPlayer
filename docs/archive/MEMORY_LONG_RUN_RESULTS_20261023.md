# Memory-assisted identification: longer local replays

Source: `comparisons/memory-selection-long-20261023T170247Z`.
Both Balanced replays used the same verified saved start and executable SHA256
`c52d715313db501e2d86e0583464d81fc6f6cc6a5f936666d5b651d8178d3ff9`.
Both finished at the requested horizon, without a terminal technical stop.

| Measure | A | B |
|---|---:|---:|
| Completed turns | 100 | 100 |
| Elapsed seconds | 1139.66 | 1153.01 |
| Memory identity resolution events | 125 | 87 |
| Cities, initial → final | 4 → 4 | 4 → 4 |
| Population, initial → final | 12 → 29 | 12 → 29 |
| Technologies, initial → final | 4 → 13 | 4 → 12 |
| Gold, initial → final | 246 → 203 | 246 → 173 |
| Observed city gains/losses | 0/0 | 0/0 |
| Logged rejected moves | 24 | 11 |
| Logged frontier decisions targeting (58, 20) | 30 | 9 |
| Suspected upkeep-loss events | 8 | 10 |

## Interpretation

The controller completed 200 turns and logged 212 memory-assisted identity resolutions.
All resolutions used `memory_selection_unique`; these replays do not supply longer-run
evidence specifically for the identical stacked-unit branch. Resolution events are
deduplicated observations, not independent demonstrations that every order moved the
intended unit. There was no old-controller control arm, so a causal reduction in the
failure rate has not been measured.

Identification difficulty did not disappear: each replay retained eight diagnostic
evidence events. A recorded six missing markers, one ambiguous marker and one need
for a map anchor; B recorded eight missing markers. These were not terminal failures;
the diagnostic count should not be treated as an exhaustive ambiguity rate.

The longer test exposed a separate progress problem: explorers repeatedly selected
frontier (58, 20), with late-run rejected approaches from (58, 19) and (57, 19).
The bot can now continue running while wasting movement. Persistent blocked-edge
and failed-target memory across turns is the next clear reliability target.

Both empires grew population and technology but remained at four cities, with no
observed captures. Upkeep-loss events are explicitly heuristic, not confirmed causes
of death. They justify reviewing support accounting rather than asserting 18 proven
upkeep disbands. These runs demonstrate longer operational stability, not conquest
success or a winning strategy. Both jobs ended normally at their turn limits.
