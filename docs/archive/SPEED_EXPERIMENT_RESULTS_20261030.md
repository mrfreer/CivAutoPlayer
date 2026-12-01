# Speed experiments: first-pass results — October 30, 2026

We worked through the ten ideas in order, using analytical screens, microbenchmarks, offline replays and selected live pilots. **This is a first pass, not ten completed full live experiments.** The best candidate is exact-pixel caching of the read-only menu row scanner. The most immediately reusable development tools are the profiler, focused regression course and recorded-decision replay.

## The profiler found the useful target

The initial larger-empire normal-play sample spent about 61% of measured controller-step wall time sleeping, 22% in OCR, 0.81% decoding memory and 0.27% planning. Startup and first-turn management are recorded separately. The two-turn sample is small and workload-specific.

A follow-up ten-turn call-site profile located **11.15 seconds in `menus.rows` OCR calls**, versus **0.03 seconds in unit-panel OCR calls**, within its measured normal-play steps. This explains why optimizing only unit-panel text had limited leverage. Sleep call sites, memory reads, capture, menus, planning, input and recording are also retained.

The profiler reports exclusive categories that partition its instrumented main scope. Inclusive function times overlap and must not be summed. It measures wall time, including scheduler delays and instrumentation overhead, rather than CPU time. The normal-play phase labels controller steps after the first native turn; small amounts of unscoped main-loop overhead remain in the main/startup bucket.

## Targeted menu-cache pilot

| Workload | Control timed main wall, seconds | Cache timed main wall, seconds | Observed reduction |
|---|---:|---:|---:|
| Early game, 10 native turns | 70.29 | 61.06 | 13.1% |
| Larger empire, 2 native turns | 207.67 | 169.49 | 18.4% |

Both pairs had matching decoded initial-state fingerprints, equal save/map inputs, unchanged controller source and exact native horizons. All four runs had zero recorded control errors. The cache had 172 hits/129 misses in the early pilot and 265 hits/323 misses in the larger empire.

The cache stores the deterministic output of `menus.rows`, whose OCR reads use `learn=False`. It requires exact scanned-region pixels, bounds, ink and OCR dictionary. It returns independent character lists and retains a bounded 16-entry LRU. Fresh screenshots, scene interpretation, native-turn checks and selected-unit command guards still execute. Cached text does not authorize an action.

**240 scan cases across 120 saved screenshots passed**, using the existing RGB/320x200 nearest-neighbor fixture normalization and both full and cropped scans. OCR learning state was unchanged. Nineteen tests of the new timing, reversible emulator, cache and scheduling tools passed. The focused existing controller obstacle course passed another 60 tests.

These are one live pair per workload, not a reliable long-run effect estimate. Control timing varied in earlier runs; host load and game/render timing are not perfectly controlled. The timed main excludes interpreter import, file copying, external DOSBox startup and cleanup. There is no demonstrated improvement in victories, captures or survival, and the candidate has **not** been added to the default bot package.

## All ten experiments and decisions

| # | Work performed | Result and current status |
|---|---|---|
| 1 | Exclusive timing profiler; initial early/late saved starts and extended early call-site run | Complete. Repeated menu scans and waits are the main measured costs. |
| 2 | Verified matching-start ten-turn control and temporary 20,000-cycle enemy-processing pilot | 66.9 versus 71.1 seconds of timed main wall; do not adopt. All cycle changes were restored. An earlier title-parser fixture failure was stopped and excluded; its raw records are retained. |
| 3 | 1,000 production-planner calls versus thread-pool dispatch | About 8.8 versus 16.5 ms; equal decisions. Planning occupies only 0.27% of the larger sample. No live planning pipeline was implemented. |
| 4 | Analytical upper-bound screen for task-specific decoding | Eliminating all measured decoding could save only about 0.81% on this sample. Defer a decoder rewrite; no decoder prototype was benchmarked. |
| 5 | Exact panel cache, read-only end-turn cache, then profiler-targeted menu row cache | Panel-only results were mixed. The targeted scanner cache produced the promising live results above. Candidate remains experimental. |
| 6 | Replay of 500 recorded roster-refresh arrivals through a bounded scheduling proposal | No queue or visit savings at one routine visit per turn. Urgency labels are missing; no live inspection policy was enabled. This does not settle all city-inspection scheduling. |
| 7 | Counterbalanced default/single-logical-CPU OCR microbenchmark | Samples were about 27–29 ms. This is too small and narrow to establish worker throughput. Process affinity was restored; full multi-worker isolation remains untested. |
| 8 | Labeled controller obstacle-course scaffold: notice recovery, roster freshness, campaigns and project safety | 60 existing regression tests passed in about 1.9 seconds. Early/late live baselines are retained as companions. Dedicated live saves for every proposed failure scenario still need assembly. |
| 9 | Exact-context production replay and reusable command-line runner | 376 decisions replayed with zero mismatches; six records lacking exact context were skipped. Planner evaluation took under 0.01 seconds. It does not test UI, movement or combat. |
| 10 | Executable staged allocation protocol and disjoint save/map manifest | Ten-turn screening, 50-turn medium, 200-turn final protocol prepared. Actual archived save/map hashes are disjoint. Medium/final trials have not run; no compute saving is claimed yet. |

The archived final positions are held out from this speed-candidate evaluation; they are not newly generated worlds or historically unused saves. Candidates should advance only after correctness and speed gates pass. No selection based on final outcomes is permitted.

## Useful commands

```powershell
python -m unittest test_timing_profiler test_speed_prototypes test_emulator_turbo_trial
python tools/replay_decision_corpus.py --expect-identical
python tools/run_timing_baseline.py --position early --turns 10 --max-seconds 300
python tools/run_timing_baseline.py --position early --turns 10 --max-seconds 300 --panel-cache rowscache
```

The live command launches one owned local DOSBox and stops it at the horizon or cap. Inputs, private glyphs, diagnostics and timing data stay in a timestamped comparison folder. Use the retained STOP file mechanism to cancel a diagnostic run.

Detailed evidence: `build/speed-experiments-summary-20261030.json`, `build/speed-first-pass-20261030/results.json`, `build/menu-rows-corpus-audit.json`, `build/speed-tools-tests.log`, and the raw comparison roots linked by those receipts. Earlier panel-only pairs are preserved in `build/speed-experiments-first-panel-pilot-20261030.json`; the intermediate end-turn-cache follow-up is in `build/speed-experiments-panel-followup-20261030.json`. No telemetry was uploaded, model trained, server changed or production speed setting promoted. All diagnostic live runs are finished.

**Completed validation update:** six repeated matched pairs were all faster, with a 9.5% median time reduction. The two 20-turn held-out comparisons showed a 31.0% reduction and a 2.0% increase, so the final speed gate failed. All 688 correctness tests passed, with zero mismatches across 1,007 oracle-checked cache hits. Keep the candidate experimental. See [the completed validation report](MENU_CACHE_VALIDATION_20261030.md) for the deadline amendment, retained unfavorable result, input audit and limits.
