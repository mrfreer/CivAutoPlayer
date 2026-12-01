# Frontier-first exploration

Update: explorers reserve frontier assignments for three turns, refreshing
them while active. Other explorers prioritize unknown tiles outside those
assignments and favor destinations more than three tiles from other targets.
This encourages spreading north/south or east/west according to geography,
rather than grouping for combat strength. Separation is a scoring preference:
a shared passage or sole reachable frontier is still usable. Stale assignments
expire so dead or reassigned scouts cannot reserve regions indefinitely.
The assignment update's short live trial demonstrated separate north/south
explorers, then stopped at the known government-menu failure after 32
completed turns. See `EXPLORER_SPREAD_TEST_20261018.md`; there is no matched
old/new live comparison. Destination-level
cooldowns for stalled approaches remain a separate follow-up.

Explorers accumulate terrain actually recognized on screen, using the verified
unit position to place each viewport on the wrapping world map. This planner
does not read undiscovered terrain from the game's full memory map. Unknown
pixels do not erase previously observed terrain when the screen scrolls.

Reachable land viewpoints are ranked by adjacent unknown tiles divided by
route length and a revisit penalty. Actual frontiers outrank villages; a
viewport edge alone is no longer a frontier. Views that have already been
visited without resolving their adjacent unknown tiles are not repeatedly
selected until that frontier's observed information changes. Known water,
foreign-stack/treaty blocks and remembered rejected movement edges constrain
routes. Defenders required at home and counterattack reserves keep their
existing roles rather than being reassigned as explorers.

With no reachable frontier or verified location, explorers skip the turn and
remain available for new information rather than walking randomly or
fortifying permanently. If world-coordinate matching is unavailable but a
screen position exists, the local fallback still prioritizes visible fog
boundaries over villages and does not treat screen edges as discoveries.

Validation: 205 automated tests pass (`build/exploration-spread-tests.log`), including
frontier priority over huts, fully known viewport edges, water barriers,
east-west wrapping, rejected edges, scrolling persistence, revisit preference
and repeated no-gain viewpoints, north/south separation, assignment expiry
and the sole-frontier fallback. Build: `dist-exploration-spread/Civ Auto Player.exe`.
This is rule-based exploration, not a change to the offline ML model.

The previous production safeguards and counterattack policy are included.
The subsequent single-game trial reached 129 turns before its ten-minute
limit, with live frontier orders and growing sampled terrain coverage. See
`EXPLORATION_TEST_20261018.md`. Repeated approaches and explorer coordination
remain weaknesses; no old/new performance comparison or win improvement was
established. The known intermittent menu-recognition blocker remains.
