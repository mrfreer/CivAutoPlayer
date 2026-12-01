# Capture-first status

An ordinary-run city capture remains unverified. The local candidate is
`capture_priority_v13`; it has not replaced the published server bot.

The artificial control smoke test captured **Gaza at 80 AD, turn 4**, following
two Catapult city-attack orders. A read-only watcher recorded city 24 changing
from Egyptian ownership (4) to Roman ownership (1). The captured screenshot
independently shows the newspaper announcing the Roman capture and 31 gold.

This was a deliberately weakened test fixture: existing troops were rallied,
nearby Egyptian relief units were moved away, and the target began with a
Militia instead of a Phalanx, no improvements, and no accumulated shields.
It proves the input/combat/capture sequence works, not that the full strategy
has improved. These records are local, evaluation-only, and excluded from
training and uploads. The exact recipe is in the trial's `SCENARIO.json` and
`SCENARIO_README.md`.

The earlier prepared Phalanx-city test reached and sent three attacks but did
not capture the city before its wall-clock limit. The latest unmodified v12
trial completed 40 turns with one campaign launch and no city attacks/captures.

The important control fixes prevent unidentified units from falling through to
Fortify, recheck the panel before the first key, validate lone candidates against
visible city anchors, and resolve equivalent stacked attackers by observing
which unit actually moved. City-title matching also handles an unambiguous
missing letter, such as BY?ANTIUM. Campaign changes favor usable rally points,
available force, earlier aggressive launches, and weaker reachable alternatives.

All **343 automated tests**, seven frozen screen cases, the native worker
manifest check, and ZIP integrity check passed. Windows candidate package:
`build/CivAutoPlayer-Windows-20261021T010708Z.zip`.

The next proof is `comparisons/capture-priority-normal-20261020`: the same frozen
candidate, the original unmodified 1 AD save, 20 turns or 15 minutes. Its results
stay local. Success requires a verified enemy-city ownership change after an
actual attack; planning, launching, founding, and the artificial capture above
do not satisfy that acceptance test.

Evidence:

- `comparisons/staged-siege-basic-20261020/ownership-evidence/ownership-change.json`
- `comparisons/staged-siege-basic-20261020/ownership-evidence/ownership-change.png`
- `build/capture-priority-candidate.json`
