# Desktop stability test — October 28, 2026

The planned four-bot, two-hour test ran from 12:59 p.m. to 2:25:58 p.m. Eastern, about 87 minutes. The controller stopped on memory_reserve (configured available commit threshold: 512 MiB). This is a host resource stop, not evidence of a bot memory leak. All supervisors exited zero. The four final attempts marked user_stop were interrupted by this controller stop, not manually stopped by the user and not technical failures.

Ten attempts produced 2,463 native turns: six defeats, four interrupted games, zero unexpected technical terminal failures. Restarts after defeats operated. The longest game lasted 520 turns but never exceeded one city.

There were 2,174 readiness wait/result cycles and no readiness timeouts. All 131 recorded emissary prompt inputs had verified prompt advancement. Accepted worker jobs totaled 49: 27 irrigation, 19 roads, three mines. No worker-notice recovery or preflight-rejection event occurred; ordinary irrigation received substantial exercise, but rejected-job recovery was not directly exercised by this batch.

Three attempts reached four cities; no attempt exceeded four. Ten observed own-to-foreign city ownership transitions demonstrate a city-retention problem. Final snapshots can precede defeat scenes and should not be read as definitive end-of-game empire sizes.

There were six counterattack orders, zero campaign/opportunistic city-assault orders, and zero confirmed enemy-city captures. The defensive counterattacks are orders, not proof of successful combat. Unit selection still triggered 505 retry events (about 20.5 per 100 native turns); event counts alone do not establish elapsed cost or wrong-unit commands.

Conclusion: the repaired build ran without the previous technical terminations during this window, but larger armies and city-defense/campaign follow-through remain unresolved. Independent maps and unequal attempt counts do not establish personality rankings or causal improvement. Longer survival alone is not a sufficient success metric: the 520-turn game had only one city.

Recommended next work: trace the ten city-loss transitions and why no city-assault orders were issued, then test one specific repair on matched starts. Before another long batch, restore adequate available commit headroom. Records remain local; no training or uploads occurred.

Detailed evidence: build/two-hour-irrigation-results.json. Raw batch: batches/attacking-2hour-20261028T165901Z.
