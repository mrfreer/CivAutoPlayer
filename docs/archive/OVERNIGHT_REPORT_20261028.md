# Overnight findings — October 28, 2026

The twelve-worker desktop soak completed its twelve-hour window, ending at
11:03 a.m. Eastern. All twelve supervisors exited normally. Games generated
**160 attempts and 45,176 completed native turns**. The longest attempt reached
603 turns; 32 attempts reached at least 400 turns. This is operational endurance
data, not a matched policy or personality comparison.

## Gameplay evidence

- 127 of 160 attempts reached at least two cities; 76 reached four or more.
- Largest observed empire: seven cities, reached in two attempts.
- 33 attempts never exceeded one city. Expansion remains inconsistent.
- Five distinct foreign-city ownership acquisitions occurred in five separate
  games. Four have matching Catapult attack orders and ownership changes.
- 27 city-attack orders were logged. Repeated orders are not independent attacks
  and cannot supply a per-attack success rate.
- No game recorded two distinct first-time enemy-city captures. The two-city
  objective remains unmet.

| City acquired | Profile | Native tick | Evidence |
| --- | --- | ---: | --- |
| Birmingham | science | 200 | Ownership change; Phalanxes present; combat not established |
| Kashgar | science | 246 | Catapult orders followed by ownership change |
| Madras | surprise-attack | 205 | Catapult orders followed by ownership change |
| Bangalore | builder | 230 | Catapult orders followed by ownership change |
| Nuremberg | surprise-attack | 234 | Catapult orders followed by ownership change |

Decoded ownership changes are game-memory evidence. Birmingham lacks a matching
city-attack record in the inspected events, so its cause is not established.
Capture counts exclude barbarian cities, founding and recaptures of previously
owned cities. Unequal worker counts and independent maps do not justify ranking
Science, Builder or Surprise Attack by these outcomes.

## Endings

81 attempts ended in confirmed defeat. **67 ended with actionable technical
failures.** Twelve final games were cut off by the scheduled run deadline and
are censored, not failures or defeats. The batch result files classify those
batch_time_limit endings as technical_failure; this report separates them.

| Recorded ending | Attempts |
| --- | ---: |
| enter_stalled | 13 |
| defeat | 81 |
| unit_readiness_timeout | 46 |
| unit_selection_unstable | 1 |
| acknowledgement_stalled | 4 |
| batch_time_limit | 12 |
| unit_identity_unresolved | 1 |
| unknown_fullscreen | 1 |
| watchdog_stall | 1 |

## Main technical finding: failed irrigation and readiness

All 46 unit_readiness_timeout attempts have the same final worker-job message:
can't irrigate, followed by selecting another job. All show a Settler with moves
remaining at timeout: 45 say Moves: 1 and one says Moves: 0.2. Their raw selector
owner/displayed pair is consistently -3988 / 5114, with varying cursor IDs.

Forty-five of the 46 timeout screenshots share the same red-banner pixel mask
as an inspected CIVILIZATION NOTE screenshot. The remaining screenshot has no
visible banner. This points to a repeatable interaction between failed terrain
work, notice/mode recognition and the new readiness gate. It is not the brief
AI/selection transition covered by the three-turn pre-release smoke test.
The gate is now the largest stopping category and needs targeted repair before
another endurance batch. The data does not establish that guessing a selector
or accepting the cursor field alone would be safe.

Evidence indexes: build/readiness-timeout-worker-context.json and
build/readiness-timeout-header-audit.json. Representative case:
worker-01/trials/attempt-0004/episodes/20261028T052810_639e0738/diagnostics/
020309_unit_readiness_timeout.png within the batch directory.

## Other concentrated failures

The 13 Enter-guard stops consist of ten find_city contexts and three dialog_text
contexts. Four acknowledgement stalls followed rival-spaceship announcements.
The one unknown_fullscreen screenshot reads Egyptians build space ship; it is
another spaceship-notice handling case, not evidence of a DOS crash.

These three families—46 irrigation/readiness cases, 13 confirmation cases and
five spaceship-notice cases—account for **64 of 67 technical failures**. The
remaining cases are one unstable selection, one unresolved unit identity and
one native-progress watchdog stall. The watchdog's log repeatedly preserved
Rome's invested project without progressing the turn; the supervisor's
watchdog_stall reason takes precedence over its graceful user_stop summary.

Emissary handling recorded 2,046 inputs with verified prompt transitions and
no emissary_stalled ending. Enter/dialog failures elsewhere remain unresolved.

## Recommended repair order

1. Reproduce the failed-irrigation CIVILIZATION NOTE interaction, recognize and
   route its scene before unit readiness, verify safe bounded dismissal, and
   confirm recovery by actual native-turn progress. Retain strict ID checks.
   Include positive-move Settlers and failed terrain orders in regression tests.
2. Replay find_city confirmation failures and repair their shared transition /
   retry-budget handling rather than adding city-name-specific exceptions.
3. Test spaceship-notice recognition and acknowledgement across its render and
   fade phases using all five failure examples.
4. Retest on matched saves, then repeat endurance collection. Analyze the four
   Catapult-backed acquisitions separately to identify a repeatable offensive
   sequence and continuation toward a second city.

No fixes or new games were launched during this review. Records remain local.
The evaluation run is not automatically added to model training. Raw batch:
C:\Users\David\Downloads\CivAutoPlayer\batches\attacking-12hour-20261028T030320Z
Machine-readable analysis: build/overnight-20261028-analysis.json.
