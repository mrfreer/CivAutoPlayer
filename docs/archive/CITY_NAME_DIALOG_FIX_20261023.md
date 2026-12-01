# City-name dialog misclassified as unit identification failure

The first Army Aggressive run in the surprise-attack pilot stopped after 73
completed turns, during observed turn 74, with `unit_identity_unresolved`.
Its final screenshot shows a **City Name...** text-entry overlay, not a bare map:
`comparisons/surprise-attack-prepared-20261023T193736Z/jobs/start-01-A/attempt/episodes/20261023T194344_de7922e6/diagnostics/155329_unit_identity_unresolved.png`.

The overlay has a white body and a black input rectangle, without the enclosing
black frame required by the generic gray-dialog recognizer. The map and the
Settlers sidebar remain visible behind it. The bot therefore attempted unit
identification and eventually sent bounded selection-advance spaces into a text
field before stopping. This failure does not establish that the unit selectors
were wrong.

The new recognizer requires the exact City Name... title, intact input rectangle
and white dialog body. It routes the overlay before normal unit handling and
classifies it as a popup. The handler preserves a readable existing name. For a
blank field it selects a unique Outpost number from the fresh city roster, types
the name and verifies the field before confirming. An unverified field stops
with a specific diagnostic instead of blindly submitting or issuing unit orders.
The semantic Enter guard recognizes the name-entry context and still bounds
unchanged confirmations. Menu confirmation alone is not logged as a city founded;
the ordinary subsequent observation must verify that.

Validation: 455 tests passed, including a regression using the actual failed
screenshot, missing-border and wrong-title negatives, unique naming, preservation
of existing names, failed text verification, step dispatch priority and bounded
confirmation. The final executable passed 17/17 offline screen checks and the
new worker package passed its manifest check. Live recovery at a founding prompt
is pending in the restarted comparison.

Local package: `build/CivAutoPlayer-Windows-20261023T200002Z.zip`.
The earlier comparison and its failed attempt remain unchanged. A fresh six-game
comparison uses the fixed executable, the same saved starting positions and
frozen OCR, with Army Aggressive versus Surprise Attack, 100 turns per job, one
game at a time, one-hour job limits and pause on technical failure.
New folder: `comparisons/surprise-attack-city-name-fix-20261023T200050Z`.
Session pointer: `build/surprise-attack-comparison-session.json`.
No remote deployment or telemetry transfer was performed.

## Live follow-up

Both start-01 profiles completed 100 turns. Each confirmed the existing names
Carthage and Nicopolis, and subsequent memory observations contained both cities.
That verifies live recovery through the name dialog; the generated-name branch
remains covered by regression tests rather than this live evidence. Target route
cooldowns activated once in A and twice in B.

The larger start-02 Surprise Attack run hit its one-hour wall limit at 49 completed
turns. It recorded no surprise-policy opportunities, and its result is retained as
an incomplete technical/time-limit result. The three remaining jobs were continued
with the same executable, inputs and limits; the timed-out job was not retried.
