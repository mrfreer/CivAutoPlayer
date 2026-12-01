# Exploration routing improvements — October 26, 2026

The land exploration planner now shares scouting knowledge, retains useful goals, coordinates frontier assignments, and prefers connected roads. This addresses repeated planning and backtracking; it does not establish an improvement in game survival or victory rate.

## What changed

- A unit staying in place during repeated planning counts as one visit. Moving away and returning counts as another.
- Scouts share viewpoints that failed to reveal additional tiles, instead of repeatedly sending another scout to the same unproductive spot.
- A still-useful target receives a modest commitment bonus. Fully revealed, blocked, and expired targets can still be replaced.
- Target scores consider distinct unexplored tiles and nearby frontier breadth. Another available scout's position and assignment discourage duplicate trips without forbidding shared access to the only remaining frontier.
- Known connected roads receive cheaper route costs (1 versus 3). This is a routing heuristic, not a full movement-point simulator. Routes still respect known land, blocked tiles, and remembered rejected edges.
- The native explored mask replaces coarse screen-derived map knowledge on each review. This removes phantom terrain while retaining the game's previously explored map.
- Each exploration order records its unit, origin, direction, target, route cost, estimated reveal, and goal commitment/change for later analysis.

Recurring land audits and the existing boat rules remain in use. Unproductive or failed routes do not prove the continent fully explored. This change focuses on land scouts; naval routing was not optimized here.

## Controlled diagnostic comparison

Two scouts received the same starting point and revealed terrain on 11 fixed maps: eight generated maps and three starting locations on one saved game's geography. Each case allowed 80 turns. The simulator reveals adjacent tiles and permits one move per scout per turn. It excludes enemies, combat, roads, movement bonuses, and game UI failures. Hidden geography belongs only to the simulation; planners route through revealed land.

| Metric | Old planner | New planner |
|---|---:|---:|
| New tiles revealed | 5,348 | 5,341 |
| Moves | 1,744 | 1,725 |
| Immediate returns to previous square | 43 | 22 |
| Target changes while old target still had fog | 38 | 9 |
| Turns with both scouts on same square | 2 | 2 |

The new planner produced 49% fewer immediate returns and 76% fewer target changes while the previous target still had fog. Total reveal was effectively unchanged (seven fewer tiles, 0.13%). Results varied: generated case 40 lost 45 tiles while case 43 gained 70. The evidence supports steadier routing, not a claim that every map explores faster. Co-location did not improve.

The cached new planner took about 17.1 seconds versus 8.8 seconds across all simulated orders on this computer (roughly 10 milliseconds per order). It does more route scoring; these timings are approximate and are not whole-game speed measurements.

Baseline source: `build/exploration-old-planner.py`. Reproduction: `python tools/benchmark_exploration.py`. Detailed results and source hashes: `build/exploration-planner-comparison.json`. These diagnostic results are excluded from training.

## Validation

518 regression tests passed; all 37 saved-screen checks passed. The new package completed one isolated 20-turn Science game, with recurring exploration reviews. It emitted 12 exploration orders. Frozen source, package manifest, worker startup check, and ZIP hash were verified. Version: 20261026T183032Z. No long batch or remote deployment is part of this change.
