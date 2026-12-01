# City losses and attack pipeline — October 28

Read-only analysis of `batches/attacking-2hour-20261028T165901Z`, using all ten episodes, production decisions, verified identity events, sent inputs, campaign events, and native-turn ownership snapshots. No bots were started, source behavior changed, records uploaded, or models trained.

## What happened to the attackers

Only the aggressive worker's two games contained observed siege units: three Catapult slot/type histories in total. The other eight attempts contained no observed Catapult, Cannon or Artillery. A production choice is not a completed unit: balanced Carthage chose Catapult at event turn 179, then Phalanx at 184; no Catapult was observed in that game.

In aggressive game `20261028T165905_c6ff03c8`, Catapult #4 first appeared at native turn 238 in Caesarea (24,30). It was still at that city at turn 325, an 87-turn interval. Identity resolution repeatedly identified it successfully. The next associated `act` inputs across the episode were 89 Space commands and two movement commands. This is direct evidence of repeated waiting, rather than failure to identify that Catapult. Association stops at another identity event or game clock; it is not a reconstruction of every action on the unit.

In the second aggressive game, the first Catapult appeared at native 132 and remained at (51,40) through native 157. Its associated act inputs were 25 Space commands. Another Catapult appeared at native 157 immediately before the resource stop. No city assault was ordered.

The only two campaign plans both occurred in the first aggressive game:

1. Event turn 39: target (17,20), with zero recruited attackers or escorts. At event turn 40 the plan explicitly withdrew because `target_now_peaceful`. This is an intentional treaty rule, not a lost command.
2. Event turn 326: a recapture plan targeted the newly lost Rome (19,30). It recruited Catapult #4 and Phalanx #1. The Catapult reached rally (21,28) by event turn 328. The escort was still recorded as parked at Rome; its roster activation was verified in Caesarea at event turn 331. Rally status changed between (21,28), home (24,30), and (19,28). The force never met the launch conditions before defeat. At the end, retained guard was one while required guard rose to two and then three. No `campaign_launched` or `campaign_attack_order` event occurred.

The code explains why assembly can block launch: `Campaign.update` requires attackers and escort together at the current assembly square, awake, sufficiently strong, and with the home guard retained. `assembly_square` rejects rally locations near field attackers and can fall back to the base. The recorded rally changes and separated members prevented this plan from launching. A moving safety assessment should not silently leave members pursuing different destinations.

Economy-focused profiles have another explicit gate: at least three cities, population nine, 30 gold, and no city in disorder. Five of their eight games never met this gate at any recorded native boundary. The other three qualified at 65 boundaries (builder attempt 2), 36 boundaries (balanced attempt 1), and 103 boundaries (science attempt 1). Their absence of campaigns cannot all be attributed to this gate. Idle target candidate rejection reasons were not logged, so peace, known route, target strength, distance and available home guards cannot be apportioned retrospectively.

Outside campaigns, siege deployment also returns no order when no eligible city approach or exploration route exists, or when the home guard cannot be spared. The existing logs do not identify which return branch produced each Space command. Do not infer that every wait was unreasonable or solve this by blindly overriding peace or guard constraints.

## All ten observed ownership losses

Native turns below are actual game counters. The garrison column is the decoded/cache-assisted roster in the last recorded own-city snapshot, **not proof of living defenders**. Nearby enemies come from diagnostic hostile-unit records within three squares; absence does not prove no attacker or no diplomatic takeover.

| Run suffix | City | Loss turn | Recorded units at city | Nearby hostiles | Rioting | Gold |
|---|---|---:|---:|---:|---|---:|
| c6ff03c8 | Rome | 326 | 5 | 1 | No | 80 |
| 85ea296f | Rome | 330 | 2 | 7 | No | 43 |
| 2e4ea00d | Byzantium | 226 | 2 | 5 | No | 26 |
| 2e4ea00d | Nicopolis | 233 | 2 | 4 | Yes | 6 |
| 2e4ea00d | Caesarea | 254 | 2 | 3 | No | 11 |
| b08f82e3 | Carthage | 195 | 4 | 6 | No | 22 |
| b08f82e3 | Rome | 210 | 7 | 7 | Yes | 29 |
| fbc6d89e | Rome | 214 | 3 | 5 | No | 14 |
| 3319b33f | Rome | 520 | 1 | 2 | No | 19 |
| c781200e | Carthage | 283 | 2 | 0 | Yes | 84 |

Eight losses had recorded hostile attackers within three squares immediately beforehand. Three cities were rioting. Eight had less than 50 gold, limiting emergency purchases. These are observed conditions, not a causal breakdown of defeats.

Specific production follow-through failures worth replaying:

- Builder Caesarea chose Phalanx at event turn 248, then MarketPlace at 252, and changed ownership at native 254. Its last own-city snapshot had a Catapult adjacent. The sequence is confirmed; whether changing production caused the loss requires a saved-state replay.
- The 520-turn balanced Rome chose Temple at event turn 510 and fell at native 520. The last snapshot had one Phalanx and an adjacent rival Knight. Long survival did not produce expansion or a durable defense.
- Balanced Rome was already rioting ten turns before its native-210 loss. Recorded nearby enemies included Catapults and Legions. Production had no shields in the last snapshots.

## The important identity limitation

`gamestate.Snapshot.units` reconstructs kind-255 units from `(civ,slot,type,x,y)` cache entries if their location matches and they have not been explicitly marked dead. `confirm_city_units` clears hidden/dead entries when a city roster is visited. The cached roster has no age or ownership-change invalidation in this path.

That matters here: the recapture campaign initially recruited a Phalanx recorded at newly enemy-owned Rome. It was later verified/activated in Caesarea. This is evidence that the planning roster and verified activation location can disagree; it does not prove that particular unit was dead. Similarly, large recorded garrisons immediately before losses do not establish that the game defeated seven living fortified defenders. A defense heuristic using those records can overestimate safety. Raw per-slot freshness was not retained in these observations, so the ten losses cannot be reconstructed as exact combat sequences.

The ordinary defense rule also uses a headcount capped at three, while project protection separately compares enemy strength with decoded garrison strength. This makes roster freshness, unit quality, and project/riot exceptions important before increasing numeric defender quotas.

## Next repairs, in priority order

1. Expose roster provenance/freshness to defense and campaign planning. Invalidate or reverify cached guards after city ownership changes and before recruiting a unit recorded inside an enemy city. Preserve exact selected-unit verification for every command.
2. Record a reason whenever siege waits and whenever a city candidate is rejected: peace, economy, guard shortage, unknown/unreachable route, target strength, escort, rally or movement. Include native turn, target and unit ID. This closes the remaining attribution gap.
3. Keep one campaign rally until it becomes unsafe; when changing it, explicitly retask all live members and log the change. Require a bounded recovery when a ready attacker repeatedly waits for assembly.
4. Replay the Caesarea production switch and the rioting Rome loss. Test a threat-aware production/riot response on matching saved starts instead of merely adding more defenders everywhere.

Detailed evidence: `build/city-loss-attack-trace-20261028.json`. Reproduce with `python tools/trace_city_losses_20261028.py`. This trace does not claim a fix or a successful follow-up test.
