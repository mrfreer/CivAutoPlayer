# Reusing verified unit identity

The opt-in quick_selection experiment keeps ordinary key timing and game
strategy unchanged. The previous shorter-wait experiment is disabled in both
arms. Existing input, Enter, turn-limit and full-identification safeguards remain.

After a full identification with a verified textured map alignment and an exact
selected-unit ID, the bot can retain a ten-second lease. The lease is scoped to
the current native turn, civilization, exact unit ID, unit identity roster and
city anchors. Current coordinates and movement points are always read fresh;
historical unit positions are not used for commands.

Reuse requires a matching readable panel, a current eligible roster entry and
the verified viewport alignment. Two fresh screen/memory samples must agree.
The immediate input guard then checks the exact selected ID and identity roster
again before a quick-path order is sent. Identical stacked units remain distinct.
Dialogs, panning, roster changes, selection changes, expiry or ambiguity clear
the lease and use the existing full identification path. A failed quick check
is not itself an instruction to move, wait, fortify or disband.

The lease deliberately cannot transfer between units or turns in this first
trial. Therefore one-move units may offer few reuse opportunities. That is a
coverage limit to measure, not permission to relax identity checks. The current
implementation does not cache failed full-identification results; existing
bounded selection recovery remains responsible for those cases.

Validation: all 622 regression tests passed, including adversarial tests of
identical stacks, changed native turns, removed units, busy/fortified units,
movement changes, panning, anchor conflicts, unreadable moves, dialogs and
selection changes during verification or immediately before input. The frozen
candidate is checked against ten source modules before launch.

The local matched comparison uses two workers and four games. The ordinary
turn-2 capital runs for 30 native ticks per arm; the later multi-city save runs
for 10. A always uses full bursts; B enables reuse. Execution order is A/B on
the early start and B/A on the later start. Paired saves, maps, seeds, glyphs,
builds, personality and DOSBox settings match. Results count full bursts,
verified quick reads, fallbacks and reasons, immediate input rejections,
selection retries, technical failures and active seconds per native tick.

Zero rejection events is not independent proof of zero wrong-unit actions.
Technical failures censor the pair; few cache hits limit the speed conclusion.
Different action counts and trajectories must be considered before attributing
timing differences to reuse. The trial does not automatically promote a release.

Results/session: build/quick-selection-comparison-latest.json. Each game has a
20-minute wall limit and a five-minute native-progress watchdog. A root STOP
file stops both workers. All records stay local. Packaged production bots and
the remote website's worker are unchanged.
