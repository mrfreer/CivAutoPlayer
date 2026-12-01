# Controller speed experiment

The first candidate tests two narrow changes: ordinary screen/movement polling
at 50 ms rather than 150 ms, and omitting the redundant early input guard for
non-Enter keys. winio.key still checks the current native turn immediately
before sending every key. Enter retains its additional early guard and semantic
confirmation context. Key hold/post-key delays, diplomacy stability sampling,
blink sampling, timeouts and exact native-turn stopping are unchanged.

This is opt-in through the fast_controller comparison variant. Ordinary games
keep their existing timing. Both benchmark arms share the same frozen build,
founding-priority-v2 strategy, Surprise Attack personality, and 10,000 DOSBox
cycles. This isolates controller timing from emulator speed and strategy.

All 612 regression tests passed. The frozen build is checked against current
source for civbot, winio, expansion_trial, expansion_policy, production,
diplomacy and confirmation_guard before launch.

Two positions are evaluated: an ordinary saved turn-2 capital and a later
multi-city diplomacy position. Each has a matched normal/fast pair of 30 native
ticks, with counterbalanced order and two workers. Active wall time is measured
between native-clock events, excluding game load. Compare only completed pairs
with matching starts; also inspect input/action counts, exact horizons, control
errors, retry stops, selection retries and unverified actions. These counters
cannot detect every missed input. Short runs cannot prove endurance reliability.

Receipt and eventual timing results:
build/controller-speed-benchmark-latest.json.
The root STOP file propagates to both workers. Each game has a 20-minute cap
and a five-minute native-progress watchdog. No uploads, server deployment,
model training or automatic stable-release promotion is performed.

The initial benchmark (comparisons/controller-speed-20261028T011842Z) exposed
a loader restriction rejecting the multi-city save before gameplay. Its records
are preserved and it was stopped; these are not speed or reliability results.
The v2 benchmark build permits multi-city starts specifically for this timing
experiment and reruns both positions rather than combining builds in a pair.

## First completed pair

The corrected build's early-game pair verified matching starts and completed
30 exact ticks in both arms. Normal timing took 94.390 seconds (3.146 s/tick);
shorter polling took 101.247 seconds (3.375 s/tick), 7.26% longer. Both had zero
control errors, Enter retry stops and unverified actions. Selection retries
were 7 versus 11, so this is not a clean estimate of wait-time savings at equal
workload. This result does not justify promoting the shorter timing settings.

A separate microbenchmark of 400 panel reads over 40 saved frames took
0.188 seconds total, about 0.47 ms/read. Simple panel OCR caching is unlikely
to account for the observed multi-second turn times. This microbenchmark is
not a live-controller profile and does not measure every recognition path.

build/controller-speed-interim-results.json preserves these interim results.
The later multi-city pair was subsequently stopped to isolate the newly
authorized quick-selection comparison. Its incomplete pair is censored; the
session receipt and SUPERSEDED.md preserve that distinction. Existing
production timing remains the default.
