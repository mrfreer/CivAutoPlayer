# Campaign wait-reason diagnostic replay

Run the first qualifying archived CIVIL2 position twice, serially, for 20 elapsed native turns each. Both replays use Army Aggressive, control strategy, the escort-followthrough fix and new wait-reason instrumentation. No production, diplomacy or launch-threshold changes are under test.

Primary diagnostic: find the first persistent obstruction between campaign launch and a city attack. Inspect `campaign_order_blocked` alongside party positions, approach, movement, proposed formation step, rejected edges, home-guard overrides, losses and ownership. A reason explains a planner choice; it does not verify execution or combat. Successful activation and launch are intermediate milestones, not captures.

The report retains raw events and counts distinct unit/turn combinations per reason, as well as event counts. Multiple reasons can occur for a unit within one turn, so categories are not independent or additive measures of lost game turns.

This repeats one familiar start to diagnose mechanics, not to estimate general strategy improvement. Historical comparison: `comparisons/escort-followthrough-probe-20261101T233527Z`. Later trajectories may differ despite matched saves and seeds.

Safeguards: one game at a time; at least 2 GiB commit reserve at launch; low-memory STOP; 15-minute cap per game; five-minute native-progress watchdog; no automatic retries. The root STOP file stops only this experiment's workers. Keep the computer awake, signed in and unlocked for capture.

Build: `dist-campaign-wait-reasons/Civ Auto Player.exe`. Runner: `tools/run_attack_operation_probe.py --wait-reasons`. Latest status: `build/campaign-wait-reasons-probe-latest.json`. The experiment retains its protocol, source hashes, frozen controller, audited executable hash, raw episodes and `operation-trace.json`.

All game data stays local. Original saves, stable worker package and website bot are unchanged.
