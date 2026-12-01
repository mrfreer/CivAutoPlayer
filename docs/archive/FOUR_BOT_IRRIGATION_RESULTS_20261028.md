# Four-bot irrigation/readiness test — October 28, 2026

Four independent fresh Prince games ran locally from 12:07 to 12:37 p.m. Eastern using package 20261028T160359Z. All four reached the scheduled 30-minute deadline. There were no unexpected terminal failures, defeats or restarts. The raw result label technical_failure is misleading here: each reason is batch_time_limit, a scheduled truncation.

| Profile | Native turns | Maximum cities | Final cities | Final technologies |
|---|---:|---:|---:|---:|
| Army aggressive | 125 | 2 | 2 | 9 |
| Builder | 199 | 3 | 2 | 18 |
| Balanced | 184 | 4 | 4 | 21 |
| Science | 198 | 4 | 4 | 23 |

Total: 706 native turns. All final snapshots had zero cities in disorder.

Readiness logged 456 wait/result cycles: 294 ready, 151 native-turn changes, 10 scene changes, and one pending result. No readiness timeout was recorded. There were 52 emissary prompt inputs and no emissary stall termination. Selection retries still occurred 91 times, so the test does not establish that repeated identification costs have disappeared.

The builder recorded seven accepted worker jobs: four irrigation, two mining and one road. No worker-notice recovery or preflight rejection event occurred. Thus ordinary irrigation was exercised, but this batch did not reproduce the rejected-irrigation failure from overnight. The separate targeted recovery fixture remains the direct evidence for that repair.

No enemy city captures or city attack-order events were recorded. Expansion reached four cities in two games; the builder peaked at three and ended with two, so retention remains a concern. This report does not establish why its city count fell.

These independent maps are a stability soak, not a matched comparison. They cannot establish personality rankings, causal expansion improvement, or a speedup. The next useful validation is longer coverage of the repaired package, retaining rejected-job diagnostics and separating scheduled stops from real failures.

Detailed analysis: build/four-bot-irrigation-results.json. Raw batch: batches/attacking-0.5hour-20261028T160755Z. No records were uploaded and no model was trained.
