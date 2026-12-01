# Escort follow-through replay results

Both fixed-controller replays completed exactly 20 native turns (230–250), with no skipped boundaries. Strategy and launch thresholds were unchanged. This is a repeated diagnostic on one familiar position, compared with earlier replays, not a randomized estimate of general gameplay benefit.

| Measure | Fixed A | Fixed B |
|---|---:|---:|
| Phalanx 20 activation verified | Event turn 2 | Event turn 1 |
| Coordinated campaign launch | Event turn 3 | Event turn 2 |
| Observed city gains | 0 | 0 |
| Observed city losses | 0 | 2 |
| Final cities | 8 | 6 |
| Final population | 37 | 26 |

Event turn numbering starts at one; these labels are not elapsed native ticks. Earlier unchanged-controller replays never activated this escort or launched a campaign, and ended with six and five cities respectively.

The intended mechanism now works in both replays: the escort's parked flag cleared, its coordinates changed, it reached the rally, and the campaign launched with Catapults 12/24 and Phalanx 20. A's initial London visit was still unverified; activation succeeded on a subsequent city-screen opportunity. Therefore the change does not establish that all Find City visits now work, nor isolate the contribution of alignment versus retry behavior.

No campaign city-attack order was recorded in either fixed run. Interception-selection events occurred (three in A, two in B), but these are not verified combat or conquests. The next bottleneck lies after assembly/launch: approach movement, formation constraints, intervening enemies and final assault readiness need explicit tracing.

B's first campaign withdrew at event turn 5 following the decoded disappearance of Catapult 24 and the `escort_lost_or_force_outmatched` condition. The disappearance is not independently proven combat loss. A second campaign assembled but finished with strength 15 against required 26.4. A continued operating without a recorded withdrawal but did not capture its target during the horizon.

A retained all eight original cities. B lost Rome and Caesarea. These outcomes are better than the historical replay endpoints, but the sample is too small and trajectories too variable to attribute general defensive improvement to this controller fix.

Recommended next task: record a specific reason whenever a marching member waits or defers, and join that with movement outcomes, party locations, approach changes and blocked edges. Replay this position to identify the first post-launch obstruction. Do not increase troop quotas or relax defense thresholds merely because no capture occurred.

Evidence: `comparisons/escort-followthrough-probe-20261101T233527Z/operation-trace.json`, per-job episode `events.jsonl` and `summary.json`. No further run, policy change or deployment was performed during this review.
