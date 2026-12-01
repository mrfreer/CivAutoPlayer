# Sequential speed experiments

Requested October 30, 2026. Work locally, retain control behavior until an
experiment passes its checks, and evaluate one change at a time. No uploads or
automatic model training. Existing game records remain intact.

| Order | Experiment | Control and treatment | Primary measure | Acceptance gate | Status |
|---|---|---|---|---|---|
| 1 | Exclusive timing profiler | Unchanged controller, instrumented early and late saved starts | Exclusive wall seconds by capture/OCR/memory/planning/menus/identity/input/sleep/recording; startup separate | Exact native horizon, no control errors, category sums do not double count | Complete: initial early/late baselines and ten-turn call-site pass; waits/OCR dominate |
| 2 | Faster emulator only during enemy processing | Current 10,000 cycles versus bounded temporary increase, restored before our input | Native-turn transition latency | Same controller guards; no extra scene/control failures; no change to persistent DOSBox settings | Pilot complete: matched ten-turn arms passed; boost was slower; disabled |
| 3 | Pipeline planning | Synchronous planning versus immutable-snapshot speculative planning, fresh validation before input | Planning latency hidden; invalidated proposal rate | No stale plan execution; compare actual decisions | Screened: executor dispatch slower; measured planning share 0.27%; no live pipeline |
| 4 | Task-specific observations | Current full decoding versus demand-driven fields with per-snapshot reuse | Decode latency, bytes read, equal decoded values/decisions | No stale cross-snapshot data or lost required fields | Analytical screen: decoding share 0.81%; defer rewrite |
| 5 | Changed-region OCR | Current OCR versus exact pixel-and-parameter keyed read cache | OCR latency/calls, equal text and learning side effects | Preserve selected-unit checks; dictionary/learning changes invalidate cache | Menu-row prototype: matched pilots measured 13.1%/18.4% less timed main wall; experimental only |
| 6 | Inspection scheduling | Existing city inspection behavior versus urgent-first bounded routine budget | Menu time and native turns/hour | No delayed imminent defense, no indefinite roster refresh deferral | Arrival replay complete: 500 requests, no queue saving at this budget; not adopted |
| 7 | CPU isolation | Default scheduling versus owned worker affinity | Aggregate throughput and tail latency | Never alter unrelated apps; restore prior affinity; matched worker workload | OCR-only affinity microbenchmark complete; not a multi-worker throughput result |
| 8 | Saved-game obstacle course | Long undirected testing versus a small labeled replay suite | Time to detect known regressions, scenario coverage | Distinguish a fixture that did not trigger from a pass; freeze saves/hashes | 60-test controller obstacle course passed in about 1.9 seconds; live companions retained |
| 9 | Offline decision replay | Prior/current planners on recorded decision contexts | Decisions checked/second and changed choices | No claim of testing UI, movement or combat; replay exact options/context | 376 exact-context production decisions replayed with zero mismatches; reusable CLI added |
| 10 | Staged test budgets | Fixed long tests versus short/medium/final screening | Useful candidates evaluated per compute-hour | Preserve fresh fixed final samples and censored outcomes; no survivor-only claims | Staged protocol prepared with disjoint actual save/map hashes; medium/final not executed |

Do not adopt speed changes merely because a microbenchmark is faster. A live
matched-start comparison is needed for end-to-end speed claims. If timing shows
a stage has negligible cost, record that result before spending on a prototype.
Queue order is a work plan, not evidence that later experiments have run.

Experiment 1 tooling: `timing_profiler.py`, `test_timing_profiler.py`,
`tools/run_timing_baseline.py`. Receipts are
`build/timing-baseline-early-latest.json` and
`build/timing-baseline-late-latest.json`; each points to retained raw runs.

The historical selector trace used overlapping inclusive times. These new
exclusive categories partition their instrumented main scope. They include
operating-system scheduling delays and instrumentation overhead, so they are
wall time rather than CPU time. Instrumentation is temporary and restored on
exit; the production bot and launcher package are unchanged.

## First-pass evidence

`build/speed-first-pass-20261030/results.json` labels the validation level of each screen. Experiment 4 is an analytical ceiling, 6 a scheduling simulation, 7 an OCR-only affinity microbenchmark, and 10 a prepared prospective protocol. These are not completed full live trials of those ideas. The archived final positions are held out from this speed-candidate evaluation; they are not newly generated worlds or historically unused saves. No production speed change has been selected.
