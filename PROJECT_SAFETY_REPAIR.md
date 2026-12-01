# Invested production preservation — October 18, 2026

Invested non-unit projects are protected by default. Nearby ships or a generic
garrison-count shortfall do not remove protection. Landed hostile combat units
must present an immediate survival emergency: within one tile of a defended
city (two for an empty city), with summed attack exceeding 1.25 times the
garrison's summed defence after veteran/fortified screening adjustments.
An empty threatened city may override. This is a conservative screening
heuristic, not combat odds; it does not claim a guaranteed battle result.
Unknown data does not establish a new immediate ground threat. Riot handling
uses the existing luxury adjustments rather than automatically sacrificing
an invested project for a Temple.

Emergency project overrides record the invested shields, screened enemy
attack, garrison strength, reason and an explicit heuristic label in logs
and production-decision traces. The offline ML model does not make this choice.

Production tracking compares both production codes and shield banks. A bank
decrease following a recent commanded switch is not treated as a completed
build. Unit production already matching the requested item closes the menu
without selecting it again. Invested building/wonder menus also close through
project preservation. Genuine same-item unit completions still trigger review.

Regression evidence: `tests/fixtures/pyramids-rome-110.json` retains the actual
95-shield Rome observation, two fortified Phalanxes, Legion and Sail positions.
The controller does not open emergency production for this state, including
when the Legion becomes adjacent. Additional cases cover empty cities,
overwhelming adjacent threats, ships alone, switches, normal completion and
redundant Phalanx selection. All 195 automated tests pass; log:
`build/project-safety-tests.log`.

Candidate executable: `dist-project-safety/Civ Auto Player.exe`.
See `PYRAMIDS_SWITCH_AUDIT_20261018.md` for the original incident. No twelve-game
collection should be inferred from a single bounded acceptance trial.

First live attempt: `parallel-test-20261018-083359` stopped on an unrelated
`Rome founded 3980 BC` city-view picture before any production decision.
That attempt is retained as a control failure, not a policy acceptance pass.
One fresh bounded retry is `parallel-test-20261018-083545`.

Retry outcome: 105 completed turns in the final result file, then the existing
`government_highlight_unknown` stop. The retry exercised closing redundant
unit selections but did not exercise an invested wonder in live play. The
recorded Pyramids incident is covered by regression, not a new live battle.
This is not a full acceptance pass and no large batch was launched. The
parallel launcher defaults to this experimental build for subsequent trials,
so future workers include the safeguards. Menu recognition remains a blocker
to scaling. Previous executable versions and all trial data are preserved.
The retry skipped nine redundant unit selections. A misleading override log
for an already-completed Barracks was corrected after the trial; this changed
logging only, not the production decision. The packaged candidate was rebuilt.
