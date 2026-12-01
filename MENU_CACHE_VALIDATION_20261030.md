# Menu OCR cache: completed validation, October 30

The cache passed the tested correctness checks and the six-pair replication gate, but **failed the final held-out speed gate**. Keep it experimental. No ordinary worker package or server configuration was changed.

## Correctness and input controls

- Full suite: 688 tests passed, zero failures/errors.
- Original scanner oracle: 674 verified cached hits during tests and 333 in a separate three-turn live run; zero mismatches across 1,007 checks. The oracle run is excluded from speed estimates.
- Independent input audit passed for all eight completed pairs: initial OCR dictionary, game assets, source files, emulator configuration and matching loaded-state fingerprints. Detailed timing profiler was disabled.
- Production decision replay: 376 exact-context cases, zero differences. This checks production planning only, not movement/combat/UI.

## Repeated live timing

Six serial matched pairs used three seeds on each of two workloads: early 20-turn and late three-turn. Order alternated. All six completed, all six favored the cache, and no control errors occurred. Median time reduction was **9.5%**: 11.4% for early and 7.5% for late. The predeclared practical gate required at least 5% overall median reduction, five of six faster, and positive medians in both workloads; it passed.

The primary clock runs from verified loaded state to the exact native-turn horizon, excluding loading. Percentages below are reductions in elapsed time, not percentage increases in throughput.

## Held-out checks

| Archived position | Horizon per arm | Control seconds | Cache seconds | Time reduction | Control errors |
|---|---:|---:|---:|---:|---:|
| start-02 | 20 native turns | 861.92 | 595.12 | 31.0% | 0 in both |
| start-03 | 20 native turns | 499.65 | 509.87 | -2.0% | 0 in both |

Both comparisons had valid matching starts and completed horizons. The final requirement that **both held-out comparisons improve was not met**. The unfavorable completed comparison is retained and will not be retried to obtain a favorable result.

The original first held-out control reached only 18/20 turns before its 600-second deadline. Its cache arm completed 20. That incomplete pair was excluded, not counted as a win. Under a contingency recorded before the deadline outcome, both arms on both held-out positions were rerun from scratch with equal 1,200-second budgets, unchanged seeds and horizons. All original records remain available.

## Interpretation and next experiment

The cache is promising, with no observed parser mismatches, but a general live-game speedup has not been established by this gate. These are a few saved positions, not representative coverage of every scene. They are developed empires held out from this cache experiment, not newly generated worlds.

Full-game decision sequences and some final metrics diverged despite matching starts. Later game RNG and UI timing were not controlled to deterministic replay; CPU load was not isolated. Consequently the 31% result cannot be attributed entirely to reduced OCR work, nor can these comparisons establish better strategy, survival or victory rate.

The next useful experiment is a fixed recorded sequence of real menu frames: run the cached and original scanners over the same ordered frames and dictionary evolution, alternate measurement order, require exact outputs, and measure scan time plus hit rate. This isolates parser cost from divergent game workloads before another rollout decision. It has not yet been run as a repeated timing experiment.

The other speed ideas remain at their documented scopes: emulator boost was an unfavorable pilot; planner concurrency and decoder rewriting were low-priority screens; full multi-worker CPU isolation, changed inspection policies, and the earlier 50/200-turn strategy protocol remain unvalidated. This report does not claim all ten ideas passed validation.

All diagnostic runs for this validation finished. Records remain local; no uploads or model training occurred.

## Evidence

- Final detailed report: `comparisons/menu-cache-validation-20261030T164834Z/deadline-extension-20261030T174620Z/REPORT.md`
- Input audit: same directory, `INPUT_AUDIT.json`.
- Raw outcomes and timing: same directory, `session.json` and `runs/`.
- Original plan, oracle, replication and excluded deadline attempt: `comparisons/menu-cache-validation-20261030T164834Z/`.
- Earlier ten-experiment screens: `SPEED_EXPERIMENT_RESULTS_20261030.md`.
