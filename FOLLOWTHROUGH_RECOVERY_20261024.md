# Identification, unchanged production, and campaign follow-through

## Verified defects and changes

The two-hour batch ended one Science attempt with the small "What shall we build in Caesarea?" prompt still open. Its highlighted Phalanx already matched memory production. The old shortcut sent Escape and returned before the production confirmation guard. In this mandatory prompt Escape did not close the menu. The unchanged-unit shortcut now follows the normal highlighted selection and memory verification path. It retains production and shields; no needless switch is made.

A worker-order shortcut likewise bypassed the selector check used by ordinary movement. It now rechecks the exact selected Settler and panel before irrigation, mining, or road orders. Busy status and consumed movement can confirm acceptance when the panel has not yet changed; the bot no longer declares a work order rejected solely because the panel remains identical.

Unit identification has an additional observed-geography fallback. A version-gated memory selector must agree with the own-unit roster, civilization, unit type, moves, home and activity flags. The visible land/water and explored/unknown pattern must then have a unique map alignment with at least forty visible terrain tiles, at least four land and four water tiles, at most seven percent mismatch, and a four-cell advantage over the runner-up. This accommodates mixed coastal pixels. Uniform, hidden, small or ambiguous views remain unresolved. The planner receives a verified screen offset; it does not invent one from the selected ID alone. The native probe's alignment had eight classification mismatches among 119 visible cells, versus 33 for its runner-up, and independently agreed with the city anchors.

Terminal identity evidence now has a dedicated bounded folder and a read-only snapshot, even if all eight early diagnostic bundles were used. The historical two failures lacked terminal selector snapshots, so these changes cannot constitute an exact replay of their final internal state.

## Campaign follow-through

Surprise-attack permission previously lasted twenty turns, shorter than the existing fifty-turn assembly plus forty-turn march budgets. A campaign can now commit an already granted permission through a fixed deadline of campaign start plus ninety turns. The deadline is pinned immediately upon planning, including a campaign planned on the last turn of its authorization window. It does not slide on refresh or renew for successor campaigns. The original probability and peaceful behavior without an authorization grant remain.

An aggressive assembly with an assigned attacker can reject the one already verified peace-treaty offer instead of waiting for three members and accepting peace while assembling. Unknown diplomacy wording and other personalities retain their existing choices. Campaign withdrawal diagnostics now distinguish a missing target from a target that became peaceful.

Military campaign movement now prefers connected existing roads and cities while respecting explored land, blocked squares, rejected edges, formation and route limits. The routing costs are a road preference, not a full Civ movement or combat simulator. These changes do not prove better capture rates.

## Roads and Settlers

A road toward a guarded forward rally could shorten travel. A road does not itself select a target or keep an army committed. No new civilian worker assignment into enemy territory is enabled. Existing safe city-road building remains; campaign routes now benefit from roads that already exist. A forward-road construction experiment can be evaluated separately once campaign follow-through is measured.

## Validation

- 504 regression tests passed, including a complete planner sequence from last-turn surprise authorization, through assembly and march, to an attack order while preserving home guards.
- Frozen recognition audit: 23/23 screens, including the exact Phalanx prompt and both recent ID failure screens. Recognition is distinct from unit-identity replay.
- Disposable native probe confirmed unchanged Phalanx production, preserved shields, closed menu, and terrain-based unit positioning. Evidence: build/followthrough-recovery-probe-latest.json.
- Final packaged ten-turn Science smoke: build/followthrough-recovery-smoke-latest.json.

No long batch, upload, remote deployment or training was requested as part of this repair. The two other confirmation-dialog failures from the previous batch are separate from this scope. The engine divide-by-zero issue remains unresolved.
