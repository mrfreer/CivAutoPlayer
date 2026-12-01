# Unit roster and committed attacks

Candidate policy: `roster_committed_attack_v16`.

The previous batch had 41 stops labeled `unit_identity_unresolved` at the two-hour snapshot. The existing decoder already listed units; the controller had no persistent way to retain a verified map alignment when visible city anchors became obscured or ambiguous. Stacks were supported only for equivalent campaign attackers.

`UnitRegistry` now indexes fresh units by `(civilization, ID)` and by map tile, removing missing records on refresh. Selection can use the panel's movement remaining and exact readable home-city name. The controller can retain a previously verified map offset only when at least twelve textured map tiles show the viewport is still stationary. Blank sea and unexplored space cannot establish alignment; a pan invalidates reuse. This is a visual check, not a claim that memory alone identifies the selected unit.

An ambiguous stack can be separated with one ordinary move into an empty, explored land tile away from enemy attackers. The controller identifies which unit actually moved using the resulting memory changes. It does not assign an arbitrary ID, found a city, or start a worker job during this probe. Probes are bounded to one per group/location/turn. Unidentified military garrisons are not moved out of cities. Unsupported ambiguity still stops for diagnosis.

The aggressive bot's launch multiplier changes from 1.2 to 0.8 of the existing conservative defense screen; its retreat multiplier changes from 1.0 to 0.5. The screen already doubles decoded defender strength, so these are heuristic commitment thresholds, not calibrated odds. Other personalities keep their previous multipliers. Home guards, a launch escort, peace treaties, verified movement and bounded campaigns remain required.

Regression coverage includes live roster removal, stacked/civilization indexing, panel filtering, viewport blink/pan cases, a saved 1991 AD failure frame, anonymous stack separation, and a campaign that launches below the old threshold and continues after a moderate increase in enemy strength.

These changes need live evaluation. Passing a saved-frame regression does not prove all 41 prior failures are fixed, and a campaign launch is not a confirmed capture. No new large batch or remote deployment is included.

Validation: all 353 regression tests passed after the civilization-scoping integration fix; the frozen executable passed all seven screen cases. The Windows package manifest was verified, and `build/all-profiles-offense-candidate.json` now selects V16 for the next desktop batch. The local-only functional trial is `comparisons/roster-attack-20261021-184915`, using an unmodified original save, bounded to five turns or 300 seconds.

Live result: the 300-second wall limit ended the check after one completed turn (the bot had entered turn 2). No unit-identification stop occurred. Two Catapults and a Phalanx were reserved for a city campaign, the escort was activated and moved toward the staging point, and Coventry retained Catapult production. No city attack or capture was recorded. Government changes, disorder handling and first city inspections consumed much of the short check. This is startup/assembly evidence only, not a completed five-turn trial or proof of improved capture success. The test's DOSBox and bot were closed at the deadline.
