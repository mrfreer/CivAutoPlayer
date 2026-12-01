# Attack-operation probe results

Both unchanged-policy replays completed exactly 20 elapsed native turns (230 to 250), with no skipped native boundaries. Loaded state fingerprints matched. A took 880 seconds and B 782 seconds. These are A/A diagnostic replays, not competing strategies.

| Result | A | B |
|---|---:|---:|
| Campaign launches | 0 | 0 |
| Attack orders | 1 opportunistic | 0 |
| Observed city gains | 0 | 0 |
| Observed city losses | 2 | 3 |
| Final cities | 6 | 5 |
| Target changes | 4 | 1 |
| Rally changes including initial selection | 7 | 3 |

## Earliest persistent execution problem

Both runs recruited Phalanx unit 20 as their escort. Every recorded assembly status showed it parked at (50,25). Neither run logged its activation. Both successfully activated Catapult 24, so activation is possible but did not follow through for this escort. This identifies a repeatable reservation-to-activation/arrival failure; it does not yet explain the precise controller branch responsible.

In B's last assembly status, three Catapults were together at the rally (44,30), with attack strength 24 versus required 12. The escort remained parked at (50,25). The home guard check also failed (0 versus required 3), so waking the escort alone would not establish launch readiness at that endpoint. A's final recorded assembly likewise failed the home guard check (0 versus required 2).

## Other findings

- Targets and rally points changed repeatedly. These changes are documented but not proven unnecessary: some respond to danger and changing ownership. Measure their travel cost and examine commitment rules before simply disabling them.
- A issued one opportunistic Catapult attack order at event turn 19. Its event explicitly says input sent, not combat confirmed. No gains were observed, and neither coordinated campaign launched.
- A lost Caesarea and Carthage; B lost those plus Rome. Do not attribute all losses to campaign recruitment without tracing defenders and enemy actions.
- Three campaign members disappeared from A's decoded state. This is not verified combat-loss attribution; summary upkeep-loss labels are also explicitly suspected.
- Identical initial state, policy and paired seed produced different outcomes. Two replays demonstrate variability, not its distribution or precise cause.

## Next step

Trace why reserved escort 20 never received verified activation or movement. Add a bounded follow-through contract: reserve -> activate -> issue route -> observe progress, releasing/replacing unavailable members with explicit reasons. Check home-base safety throughout the operation. Re-run these same A/A scenarios after a focused fix before testing greater production or larger launch minimums.

Evidence: `comparisons/attack-operation-probe-20261101T182836Z/operation-trace.json`, per-job `result.json`, and per-episode `events.jsonl`/`summary.json`. No gameplay change, deployment, training or additional run was performed during this review.
