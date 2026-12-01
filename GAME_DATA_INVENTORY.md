# Saved game data inventory

Snapshot: 2026-10-17T12:42:57.873485-04:00

Confirmed full games: **15** (all confirmed defeats; zero confirmed victories).

| Category | Unique episodes |
|---|---:|
| survived_horizon | 71 |
| unknown | 22 |
| interrupted | 12 |
| confirmed_defeat | 15 |
| unfinished | 12 |
| technical_failure | 241 |

Total: 373 unique recorded episodes; no duplicate run IDs or invalid records found.

## Confirmed full games

| Episode directory | Turns | Outcome evidence |
|---|---:|---|
| batches\validation-20261016\attempt-0001\episodes\20261016T131344_31507a7e | 6 | human |
| batches\parallel-test-20261017-120016\worker-9\trials\attempt-0002\episodes\20261017T161801_5b7e9815 | 321 | visual_scene |
| batches\parallel-test-20261017-120016\worker-8\trials\attempt-0002\episodes\20261017T160612_61828f0b | 230 | visual_scene |
| batches\parallel-test-20261017-120016\worker-2\trials\attempt-0004\episodes\20261017T162836_3e006e1c | 234 | visual_scene |
| batches\parallel-test-20261017-120016\worker-2\trials\attempt-0002\episodes\20261017T160545_6c6ab830 | 344 | visual_scene |
| batches\parallel-test-20261017-120016\worker-2\trials\attempt-0001\episodes\20261017T160027_d9be674a | 161 | visual_scene |
| batches\parallel-test-20261017-120016\worker-11\trials\attempt-0001\episodes\20261017T160132_363c82ee | 230 | visual_scene |
| batches\parallel-test-20261017-120016\worker-10\trials\attempt-0001\episodes\20261017T160125_8312446e | 196 | visual_scene |
| batches\parallel-test-20261017-120016\worker-1\trials\attempt-0002\episodes\20261017T161408_1af5c7d6 | 270 | visual_scene |
| batches\parallel-test-20261017-120016\worker-1\trials\attempt-0001\episodes\20261017T160020_7f2e8f2d | 248 | visual_scene |
| batches\parallel-test-20261017-111352\worker-4\trials\attempt-0001\episodes\20261017T151418_92efbfbb | 214 | human |
| batches\parallel-test-20261017-111352\worker-2\trials\attempt-0001\episodes\20261017T151403_682eb244 | 350 | human |
| batches\parallel-test-20261017-111352\worker-11\trials\attempt-0001\episodes\20261017T151508_316a35ec | 162 | human |
| batches\parallel-test-20261016-174035\worker-2\trials\attempt-0001\episodes\20261016T214045_57429f3c | 246 | human |
| batches\memory-pilot-20261016\attempt-0001\episodes\20261016T143340_78f5a284 | 256 | human |

The audit scans real episode metadata throughout CivAutoPlayer, excluding build/test fixtures, packaged builds, benchmarks, models, and derived memory artifacts. It honors human outcome annotations and current automatic defeat evidence. Turn horizons are not full games. Unknown endings and legacy text-only logs are not counted as confirmed full games. These are structured episode recordings, not necessarily reloadable game saves.

A further scan checked 223 terminal diagnostic screenshots from unknown/technical episodes and found no additional archaeology defeat scenes. The active batch continues to change after this snapshot.
