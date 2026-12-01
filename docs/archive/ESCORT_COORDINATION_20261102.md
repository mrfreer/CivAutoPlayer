# Escort coordination candidate

Status: experimental, disabled by default. Enable with `CIV_ESCORT_COORDINATION=1` in the controller process environment. This changes march travel only.

## Motivation

The completed raw-trace repeat at `comparisons/campaign-raw-trace-probe-20261103T005111Z` showed Catapult 24 leaving its exhausted escort at (51,30), ending at (52,31), and subsequently disappearing while the nearby Egyptian Cavalry occupied that square. The previous proximity rule allowed an adjacent escort to count as protection.

## Behavior

- The lowest-ID escort leads one travel step. Followers move onto the escort's observed square.
- The leader waits until every party member has arrived before moving again.
- Before departure, all members must be ready and have a conservative movement allowance: one point off-road or one third on a connected road edge.
- A unit may defer once per turn to allow another member to act. Further waits end its movement, bounding selection cycles.
- Unknown identity and rejected movement edges still block orders. Interception combat, city assaults, assembly and retreat retain their existing rules.
- `campaign_escort_step` records proposed steps explicitly as unverified orders; `campaign_order_blocked` records coordination reasons.

## Validation and limits

`test_escort_coordination.py` covers the recorded exposed step, exhausted/parked followers, fractional movement, escort waiting, rejected edges, identity uncertainty, horizontal map wrapping, and road/off-road simulations under three activation orders. The simulations require the party to end travel turns together and eventually reach a city assault.

Focused command: `python -m unittest test_escort_coordination test_campaign test_campaign_reasons -q`. Result: 50 tests passed.

Full suite log: `build/escort-coordination-full-tests.log`. Candidate build log: `build/escort-coordination-build.log`. Candidate executable: `dist-escort-coordination/Civ Auto Player.exe`.

Full regression result: **759 tests passed in 85.368 seconds**. The executable built successfully, and the bytecode audit confirmed all 15 checked modules match the current source, including the controller, campaign planner and trace instrumentation. Audit receipt: `build/escort-coordination-audit.json`.

This policy cannot guarantee safety: an escort can be killed, movement can fail, and the existing interception/assault logic can separate units during combat. Followers already more than one tile from the escort wait rather than routing independently; existing campaign time limits bound such stalls. The conservative movement check and bounded deferral can slow travel. Movement simulations do not model all native game mechanics.

No live-game efficacy result has been established for this candidate. The next evaluation should compare control and enabled coordination from matched saves with raw tracing, checking actual end-turn positions, siege losses, stalled turns and assault progress. The earlier trace executable contains the old policy and must not be used as the new candidate.
