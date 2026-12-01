# Eight-game fresh-start endurance results

Run: `batches/escort-endurance-20261103T025205Z`.

The run started November 2 at 9:52 PM EST and ended November 3 at 12:22 AM EST: about 2 hours 30 minutes, not ten hours. Ten hours was the deadline; the runner scheduled exactly eight attempts without replacements, and all eight ended earlier with a recorded defeat. The supervisor's `finished` means the scheduled attempts ended, not that gameplay succeeded.

| Game | Elapsed native turns | Maximum observed cities | Recorded ending |
|---|---:|---:|---|
| 1 | 154 | 0 | Defeat |
| 2 | 50 | 0 | Defeat |
| 3 | 421 | 0 | Defeat |
| 4 | 78 | 0 | Defeat |
| 5 | 317 | 0 | Defeat |
| 6 | 284 | 3 | Defeat |
| 7 | 455 | 4 | Defeat |
| 8 | 232 | 3 | Defeat |

Total: 1,991 elapsed native turns. All eight summaries began at native turn zero with zero cities. No attempt was classified as a technical failure by the runner, but this does not imply correct controller behavior. Final snapshots can precede the defeat screen (game 8 still reports one city), so terminal metrics should not be interpreted as exact post-defeat state.

## Main finding: first-city founding can fail indefinitely

Games 1–5 never observed a city. Their input traces repeatedly send Build (`b`) and then Space. In game 1, the initial Settlers remain at (71,21) with one movement point in successive turn observations, while the controller repeats the same inputs. That game records 155 Build inputs and 155 Space inputs. Games 2–4 show the same repeated pattern; game 5 also records hundreds of Build/Space inputs.

This establishes failed founding without recovery, not the underlying reason Build failed. Terrain eligibility, dialog handling and action verification require a focused reproduction. The controller needs to verify the first city actually appeared and recover or stop diagnostically when it did not, rather than accept advancing turns as useful progress.

## Escort policy was not exercised

Across all eight summary event counts there are zero `campaign_launched`, `campaign_escort_step` and `campaign_attack_order` events. Games 6–8 planned nine campaigns in total but none launched. Thus this run cannot establish whether escort-led march improves survival or assault success, despite the enabled flag and audited build.

Game 7 logged 155 blocked-order events with `no_route_with_current_constraints`; these are repeated events, not 155 independent routing failures. Its withdrawals included two `assembly_no_progress` and one `staging_city_lost`. Game 8 also had two assembly-no-progress withdrawals. Assembly/routing is a second bottleneck after first-city founding.

Recommended sequence: reproduce and fix first-city founding with verified success; validate multiple fresh starts for a short horizon; diagnose assembly routes; use a known attack save to exercise escort-led march directly before another long endurance run. Preserve the current run as failure evidence. This single-policy run has no control arm and supports no comparative effectiveness claim.
