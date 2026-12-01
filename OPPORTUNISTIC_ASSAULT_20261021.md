# More actual city-assault attempts

Policy: `opportunistic_assault_v18`.

The traced Catapult was unit 9 in worker 5 / attempt 2 of the V17 segment. At turn 325, the army gathered at (67,36) beside an enemy Knight at (66,36). A turn-326 observation still contained the Catapult with no moves remaining, while the Knight had moved adjacent to (67,37). The Catapult disappeared from subsequent records and never returned; the Knight then occupied (67,36). This strongly suggests combat loss. It does not prove the exact final blow: raw unit-slot bytes and battle animation were not recorded. See `build/missing-catapult-evidence.json`.

V18 avoids choosing a rally tile adjacent to a known hostile field attacker. Ready campaign attackers can intercept a favorable adjacent field enemy instead of considering only their city destination. A Catapult/Cannon/Artillery with a full movement point can also attack an explored, adjacent hostile city whose decoded defenders pass the strength screen, without waiting for campaign assembly or an escort. A defender remains home if the shot starts from an own city; peace treaties and unit/input verification remain required. These extra solo shots deliberately accept more tactical risk.

An absent campaign unit is now marked unconfirmed for its first missing turn. Other campaign orders wait for confirmation, and a reobserved unit resumes its role. Persistent absence on a later turn removes the unit; no unit is invented from cached coordinates. Missing-unit records still do not claim a proven combat death.

City attacks continue to use `campaign_attack_order`, with `mode=opportunistic` for the new direct shots. This event is emitted only after the attack input is sent through the verified unit-control path. Ownership changes remain the capture evidence. Selection and interception plans are separately labeled and are not counted as successful battles.

The overnight update preserves local records and the original October 22, 6:59 a.m. EDT deadline. Actual capture improvement remains unverified.

Validation: all 365 regression tests and seven frozen screen cases passed; the Windows package manifest was verified. V17 stopped cleanly for the update at 10:40 p.m. EDT. The new twelve-worker segment is `batches/attacking-12hour-20261022T024018Z`; `POLICY_UPDATE.json` links it to the preserved V17 records. Three workers of each personality use V18. No data was uploaded and no server service was changed.
