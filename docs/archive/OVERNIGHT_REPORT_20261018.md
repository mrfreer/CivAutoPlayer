# Overnight report — October 18, 2026

Checked approximately 8:07 a.m. America/New_York. All twelve final workers
ended in `time_limit`; no matching Python supervisors or DOSBox processes
remain. The preserved deadline was approximately 6:15 a.m.

## Evening and overnight totals

Includes the 18:15, 21:58, 22:10 and 22:55 batches. These used different
builds; their combined totals are collection volume, not a controlled comparison.

| Measure | Count |
|---|---:|
| Recorded attempts | 465 |
| Confirmed game endings | 247 defeats |
| Technical or unexplained stops | 170 |
| Deliberate upgrade interruptions | 36 |
| Deadline interruptions | 12 |
| Recorded turns | 110,692 |
| Confirmed victories | 0 |
| Model requests | 0 |

Five unexplained `game_exited` stops are included among the 170, not counted
as completed games. Models were not retrained or used automatically.

## Final city-spacing build

`batches/parallel-test-20261017-225514`, approximately 10:55 p.m.–6:15 a.m.

319 attempts: 162 confirmed defeats, 145 technical/unexplained stops and
12 deadline interruptions. 69,491 recorded turns; longest attempt 599 turns;
largest empire 8 cities. Excluding deadline interruptions, 47.2% of attempts
ended in technical/unexplained stops. That is not a game win rate.

| Stop reason | Count |
|---|---:|
| Government highlight unknown | 101 |
| Science highlight unknown | 27 |
| Acknowledgement stalled | 10 |
| Unexpected game exit | 4 |
| Production stalled | 3 |

No `unknown_fullscreen` stops were recorded in the final batch. This does
not establish that every previously unknown screen appeared and was handled.

Site-selection logs contain 426 destinations: 339 at distance five, 74 at
six and 13 at seven from the nearest city. There are 294 founding log entries.
All logged selected destinations meet the new spacing rule; this is not yet
an independent audit of every actual founding observation. No final founding
check denials were logged.

The movement guard logged 24,773 rejected moves. Its rejection/alternative
mechanism is active, but that volume needs investigation before declaring
movement efficient. Possible false rejection or unit-identification issues
have not been ruled out. No controlled gameplay improvement is established.

## Assessment

We collected many complete loss trajectories and better evidence of recurring
controller bottlenecks. We have not demonstrated stronger winning play or an
improved ML model. The dominant next repair is government/science highlight
verification (128 of the final 145 failures), followed by movement-efficiency
auditing and the ten stalled acknowledgements. Static replay and unit tests
did not predict these live failures, so future deployment needs a longer
live acceptance trial before replacing all twelve workers.

Raw aggregate attempt records: `build/overnight-attempts.json`.
Original screenshots, logs, events and summaries remain in the four batch
directories. `PARALLEL.md` lists the build rollout history.
