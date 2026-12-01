# Catapult 24 diagnostic — November 2

The four archived attack runs reproduce Catapult 24's disappearance, but their generic input logs cannot adjudicate its last move. Added opt-in CIV_CAMPAIGN_TRACE=1 recording: raw friendly unit slots, decoded identities, selection bytes, nearby foreign units, home-city/support context, and before/after-input screenshots. Campaign withdrawal records now distinguish missing escorts/attackers from insufficient attack strength. Tactical policy is unchanged.

Validation: 750 full regression tests passed; final focused checks passed after selector bytes were converted to JSON-safe hex. A stale packaged helper was caught by the executable/source audit before gameplay; a clean rebuild passed all audited modules.

First diagnostic: comparisons/campaign-raw-trace-probe-20261102T231721Z. A reached eight exact native turns with 201 state-trace records and no trace errors. B stopped at zero turns with user_stop. It is an incomplete two-game diagnostic, not two successful replays.

The completed replay supplies new evidence:

- Sequences 296–299: input associated with unit 24 moved it east from (49,31) to (50,31), leaving 2/3 movement.
- Sequences 301–304: southeast input associated with unit 24 was followed by a decoded position of (51,32), with zero movement. Raw slot: 003320080000ff00ff12ff15.
- Sequence 327, event turn 4: the same slot became 003320ff0000ff00ff12ff15. Its type byte changed from 08 to FF and the decoder omitted it. This establishes a raw-slot change, not merely an OCR mismatch; combat versus other loss still requires corroboration.
- Sequence 414, event turn 5: withdrawal recorded no_escort=false, no_attacker=false, attack_strength=9 and required_strength=12. The target's decoded defenders included two Phalanxes and a veteran Musketeer. This withdrawal was an insufficient-strength decision with the escort present.

The previous phrase escort_lost_or_force_outmatched did not distinguish these alternatives. Do not interpret every historical withdrawal under that label as an escort death.

On the user's explicit request to run again, started a new two-game/eight-turn diagnostic in comparisons/campaign-raw-trace-probe-20261103T005111Z. The old experiment is preserved. The UTC folder date is November 3; local start was November 2, about 7:51 p.m. Eastern. Current state is in build/campaign-raw-trace-probe-latest.json. No tactical fix or deployment has been promoted.

## Completed repeat: stronger combat evidence and a separate retreat cause

Both repeated games finished exactly eight native turns, with no trace errors. B finished about 8:05 p.m. Eastern. Both retained eight cities; neither recorded a city-attack order. These are short diagnostic runs, not evidence of general strategic improvement.

In A, Catapult 24 survived. The campaign launched at event turn 4 and withdrew at turn 6 with no missing members: attack strength 15 versus required 18.75. Its escort and attackers were present. The target contained two Phalanxes and two veteran Musketeers. Thus Catapult 24's loss is neither inevitable nor necessary for this campaign to fail.

In B, the campaign launched at event turn 3. At turn 5, Catapult 24 moved to (52,31); the escort remained at (51,30) with zero movement, while the other attacker was at (50,29). Sequence 485 rejected a proposed move to (52,32) for formation_spacing. Sequences 487–489 associate the Space input with unit 24 and show its remaining 1/3 movement dropping to zero.

Sequences 495, 500 and 501 still show Egyptian Cavalry (civilization 4, unit 9) at (51,32). At sequence 502, Catapult 24's type byte changed to FF and that same Cavalry appeared at (52,31), the Catapult's square. This strongly corroborates an enemy combat loss, rather than an OCR-only disappearance or an isolated upkeep hypothesis. There is no explicit battle-result event, so do not claim video-adjudicated combat certainty. The campaign later recorded unit 24 missing but had not withdrawn by the eight-turn endpoint.

The concrete tactical exposure is now visible: the one-tile formation constraint permits siege and escort to finish on different squares, next to an enemy attacker. The Catapult then spends its remaining movement waiting. This is a stronger next experiment target than removing identity checks or reducing retreat thresholds. A focused candidate should compare safe end-of-turn positioning/escort coordination against the unchanged controller, while preserving home guards, input verification and the target-strength retreat rule. No such tactical change has yet been tested.

Evidence: unit-24-trace-analysis.json and raw campaign_state_trace/campaign_order_blocked events in the repeat directory, especially B sequences 475–504 and A withdrawal sequence 578.
