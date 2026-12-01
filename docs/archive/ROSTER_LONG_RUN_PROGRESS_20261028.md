# Long-run progress — October 28, 2026, about 6:07 p.m. Eastern

The four-bot 12-hour desktop test is still active, scheduled to stop October 29 at 4:21 a.m. Eastern. This is an interim snapshot, not a completed overnight result or controlled personality comparison.

Five ended attempts had 957 recorded completed native turns: one defeat and four watchdog interruptions. All four worker streams share a roughly 3,395-second event gap around 5:09–6:06 p.m. Windows Kernel-Power logs confirm Modern Standby after a lid-close event at 5:07:27 p.m. and lid-related exit at 6:06:34 p.m. The watchdog terminations followed that suspension. Do not count them as four independent gameplay defects. One worker also recorded an OSError immediately after wake. Supervisors remained active and restarted fresh games.

Roster freshness received live coverage: 62 refresh requests and 34 confirmed refreshes. A request is not proof of successful refresh; the remaining requests require follow-up. No readiness timeout, rejected-worker notice stall, or emissary stall event was recorded in this snapshot.

Expansion peaks: aggressive two, builder four, balanced five, science four cities. Two own-to-foreign city ownership losses were observed. No enemy city captures or city-assault orders were recorded. The independent maps and sleep-shortened attempts cannot establish personality effects.

There were 61 siege deployment movement orders and two defensive counterattack orders. Orders do not prove successful movement or combat. Only one campaign was planned; it withdrew because the target became peaceful. Rejection diagnostics frequently identified peaceful/nonhostile cities and unknown land; these counters repeat across candidate cities and updates and are not independent opportunities. Attacker wait counts: 66 home-counterattack-reserve, 33 no eligible city approach/exploration route, two home-guard shortage, three campaign retreat. The logs now distinguish those decisions from identification failures.

Next priorities: make watchdog accounting tolerate host suspension so it does not discard otherwise viable games on wake; examine refresh requests without verified completion and siege deployment routes that repeatedly reject movement. Keep peace behavior explicit rather than interpreting lack of city assaults as missing commands. Current results support improved observability, not a proven improvement in conquest or survival.

Evidence: build/roster-long-run-progress.json; raw batch batches/attacking-12hour-20261028T202131Z. No test was stopped, extended, or reconfigured during this analysis, and no records were uploaded.
