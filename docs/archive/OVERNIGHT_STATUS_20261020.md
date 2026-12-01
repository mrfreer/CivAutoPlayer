# Desktop overnight status — October 20, 2026

Started October 19 at 6:49 p.m. EDT, scheduled deadline October 20 at 6:49 a.m. EDT. All four workers reached time_limit and the controller is no longer running. Lid-triggered standby from roughly 6:25 a.m. until 11:48 a.m. delayed final shutdown until waking. Earlier standby lasted about 26 minutes. This was not twelve uninterrupted active hours.

105 attempts: 87 confirmed defeats, 14 unexpected technical stops, four deadline stops. No confirmed wins. The batch schema labels deadline stops technical_failure; this report separates them from unexpected faults. 32,785 recorded completed turns across attempts; 56 attempts reached 300 turns and 18 reached 400.

| Personality | Attempts | Confirmed defeats | Maximum cities | Longest attempt (turns) |
|---|---:|---:|---:|---:|
| army-aggressive | 27 | 24 | 4 | 516 |
| builder | 29 | 23 | 4 | 476 |
| balanced | 27 | 24 | 4 | 495 |
| science | 22 | 16 | 7 | 595 |

The Science attempt reaching seven cities ended in defeat at turn 492, with one city in the last recorded observation. Its 595-turn attempt ended at an unknown fullscreen screen. These are independent maps, so this table cannot establish personality superiority.

55/105 attempts never exceeded one city. Expansion is a major candidate bottleneck, although this association alone does not establish the cause of defeat. The stronger early-four-city policy was built after this batch began and was not used by its workers. Its final source passed 285 tests and the portable package is available locally for the next batch. It has not been published to the server.

Road behavior: 37 observed completed road tiles; six attempts reached physical city connections. No completed weak-city reinforcement arrival was observed after the first connection in those runs. Road construction works, but faster defense or better survival is not established.

Unexpected stops: nine watchdog stalls (four clustered immediately after the earlier standby), two game exits, two acknowledgement stalls, one unknown fullscreen. Remaining stalls require individual diagnostics before attributing them to Settler loops.

Both remote services are active. Server free space is about 472 MiB, below the collector upload reserve of 512 MiB; its ingestion policy returns HTTP 507 below this reserve. Local uploader logs report HTTPError on many later episodes. Local records are retained; the website does not have a complete copy of this batch. No records were deleted or capacity purchased during this status review.

Next priorities: restore upload capacity safely; investigate the remaining stalled/unknown-screen captures; compare the stronger expansion policy against the old build on matching starting positions. Do not count losses, deadline stops and technical failures as the same outcome.

Detailed attempt data: build/overnight-status-20261020.json.
