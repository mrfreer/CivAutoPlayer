# Overnight screen recognition repair — October 17, 2026

The October 16 overnight batch attempted 200 games. None reached 300 turns.
190 stopped on unknown fullscreen displays and three on unrecognized idle
screens. These are controller failures, not observed defeats.

The saved screen audit now recognizes all 193 of those diagnostic frames:

| Screen | Count | Repair |
|---|---:|---|
| Newspaper | 95 | Match invariant wing artwork below variable FLASH/EXTRA masthead text; retain page rules and story checks. |
| World ranking | 64 | Require ranking title, civilization entry, and teal report background before acknowledging. |
| Failed quiz result | 14 | Require the complete red penalty message before acknowledging. |
| Egyptian-themed diplomacy | 17 | Recognize pale parchment plus fixed decorative border; use existing guarded greeting/answer handling. |
| Small technology notice | 3 | Recognize adjacent `take` and technology text rows, routing narrow notices through popup handling. |

The repair retains bounded waits for incomplete rendering and stops on unknown
screens. Quiz failures remain failures of the quiz answer, even though the result
can now be dismissed and gameplay continued. No claim of strategy improvement.

Regression fixtures preserve representative original diagnostic images in
`tests/fixtures`. `overnight-screen-audit.json` records the full saved-frame
recognition audit. Validation: 149 automated tests and 33 replay cases pass.

Live validation passed: 60 turns in 262 seconds, ending with `turn_limit`,
with no recognition stop. It is recorded under
`batches/parallel-test-20261017-103912`. This is a single check of the fullscreen
repairs; the subsequent narrow
technology-notice addition is covered by three captured-frame controller tests.
Short live checks do not establish long-game reliability.

Build candidate: `dist-screenfixed-final/Civ Auto Player.exe`.
