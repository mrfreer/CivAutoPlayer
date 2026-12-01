# Memory-assisted selected-unit identification

The controller now uses crosschecked game-memory selectors to help connect
the active piece to its roster slot. This is a guarded identity improvement,
not evidence that all unit-identification failures are solved. Game memory
is read only; ordinary game orders still go through the interface.

## What was found

Relative to the existing civilization-name anchor, two 16-bit fields at
`0xEEA7` and `0xEED1` followed the selected roster slot. The nearby word at
`0xEEA5` matched the active civilization. These are empirically correlated
selection/control fields; their complete internal game semantics have not
been reverse engineered.

Discovery produced 18 visual/roster reference samples from five Babylonian
unit IDs. A separate Roman saved position supplied 23 samples from seven
unit IDs. Both selectors and the civilization word agreed in all 41 cases.
The proposed offsets were frozen before the Roman comparison. Reference
labels were supplied by the existing matcher, without the new selectors;
they are not an independently human-labelled accuracy benchmark.

A six-turn run with the guarded resolver then checked which single unit's
position or remaining movement actually changed after a movement order.
All 15 eligible checks matched the ID predicted before the order. Two began
on tiles containing multiple rostered units, including one containing four.
Turn-boundary transitions and commands with no single observed mover are
not counted as successful checks. This is bounded execution evidence,
not a general success-rate measurement for arbitrary identical stacks.

Evidence and sample hashes: `build/memory-selection-validation.json`.
The isolated probes, screenshots and raw game-memory samples remain local.

## How the resolver uses it

- A fingerprint of the unit and technology tables gates the known layout.
  Unknown profiles use the existing matcher.
- Both selector fields must agree on an in-range slot belonging to our
  civilization. These bytes are also compared before and after screen
  sampling, catching selection changes even when identical pieces have
  identical sidebar text.
- The selected ID must survive roster checks for unit type, home city,
  remaining movement and activity. A valid selector conflicting with that
  roster does not authorize an order to another candidate.
- When matching units all occupy the same tile, the selectors can distinguish
  their IDs without requiring a readable city label. Ambiguous candidates
  in different locations still require map anchors or a verified viewport.
  Visible anchors that contradict the candidate are not overridden.
- Immediately before an order, the controller rereads the selector. A changed
  or inconsistent selection causes it to abandon that plan and reacquire.
- Successful memory matches emit `unit_identity_resolved`, at most once per
  unit per observed turn. Stale plans emit `selection_changed_before_order`.

## A concrete movement-reading repair

The failed budget experiment retained a Settler panel read as `Moves: 0.2`.
Candidate #9 had two thirds of a move in memory and the matching home city,
but was rejected solely for `moves_mismatch`: the old parser treated `0.2`
as decimal tenths. Movement parsing now supports the captured whole/thirds
notation as well as normal fractional readings. Other ambiguous decimal
readings remain unknown. The saved case now retains candidate #9; that
eligibility repair alone is not proof of which unit was selected.

Fixtures: `tests/fixtures/unit_identity_submoves.json` and
`tests/fixtures/memory_selection_profile.json`.

## Verification and scope

Tests cover selector disagreement, invalid slots, foreign civilizations,
unsupported profiles, identical stacks, contradictory anchors, home/activity
conflicts, selection changes before orders and per-turn evidence logging.
The final regression and executable checks are recorded in
`build/memory-selection-full-tests.log` and
`build/memory-selection-screen-audit.json`.

The final executable smoke session is referenced by
`build/memory-selection-smoke-session.json`. Only that final session is used
to qualify the release; the preceding smoke was superseded during the
same-tile/logging refinement and remains preserved.

Unreadable panels, hidden-unit cache errors, missing markers and unit-slot
reuse remain investigation targets. A slot identifies a current roster
entry, not an eternal identity after death and reuse. More live observations
are needed to measure whether technical failures decrease. No overnight
batch or remote deployment is part of this work.

## Final release checks

All 434 tests and 16 frozen screen checks passed. Both final executable
replays completed three turns from matching starts. Recorded memory-resolution
events: {"start-01-A": 5, "start-01-B": 5}. New local Windows package:
`C:\Users\David\Downloads\CivAutoPlayer\build\CivAutoPlayer-Windows-20261023T162407Z.zip`. Receipt and source hashes:
`build/memory-selection-candidate.json`. No remote publication was performed.
