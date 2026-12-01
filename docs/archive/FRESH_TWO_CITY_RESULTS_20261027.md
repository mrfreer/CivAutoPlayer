# Fresh-game two-city replication results — October 27, 2026

The four-attempt budget is exhausted and the test is stopped. It ran approximately two hours, ending before the three-hour deadline. **No enemy city capture was confirmed; the two-city objective was not reached.**

| Attempt | Native turns | Most cities | Peak observed Catapults | City attack orders | Ending |
| --- | ---: | ---: | ---: | ---: | --- |
| 1 | 400 | 1 | 0 | 0 | defeat |
| 2 | 252 | 1 | 1 | 0 | defeat |
| 3 | 228 | 5 | 2 | 0 | unit_selection_unstable |
| 4 | 239 | 1 | 1 | 1 | watchdog_stall |

Total: 1119 completed native turns. Two confirmed defeats and two technical endings. The final attempt's episode says user_stop because the watchdog requested graceful shutdown; its supervised result correctly classifies it as watchdog_stall, not a voluntary user stop or defeat.

## What this adds to the Berlin evidence

The earlier Berlin capture had three cities and two consecutive Catapult attack orders before a decoded capture, followed by securing the city ten turns later. Reusing its personality and bot seed did not reproduce that situation across four fresh starts. World geography, opponents, economy and contact opportunities are uncontrolled; no causal conclusion about a changed strategy follows.

Three new attempts never grew beyond one city. Attempt 1 survived 400 turns with only one city; survival length alone did not produce an offensive economy. The third attempt reached five cities but recorded no campaign-planning or city-attack event before unit selection failed at turn 228. Its local counterattacks are not city captures.

Attempt 2 planned a campaign and brought one Catapult to a staging square, but its recorded army had no escort and remained in assembly. An escort was a missing launch prerequisite. Attempt 4 recorded one Catapult city-attack order and a treaty-break confirmation, then later hit the progress watchdog; no ownership transfer followed in the available record. These are distinct pipeline failures rather than four equivalent combat losses.

## Reliability evidence

The four games recorded 42 emissary input records and 42 verified prompt transitions, with no emissary-stall ending. That is useful broader evidence for the repaired invitation guard, though it is not a guarantee against every diplomacy failure. The remaining technical blockers were unit_selection_unstable and watchdog_stall.

## Recommended next investigation

Start with the five-city attempt's unit-selection failure, and inspect the last attack/idle scene in the watchdog attempt. Then trace why the five-city game did not assemble a city-taking force. Across the one-city games, examine the specific expansion constraints before adding aggression: a city-taking army needs a productive base, attackers, escorts, reachable targets and dependable unit control. The test does not justify enabling the failed donor-safety or learned-ranking rules, nor simply increasing aggression.

Raw records: `C:\Users\David\Downloads\CivAutoPlayer\batches\fresh-two-city-20261027T211605Z`. Machine-readable report: `build/fresh-two-city-results.json`. Initial protocol and Berlin extraction remain in `FRESH_TWO_CITY_TEST_20261027.md` and `build/berlin-capture-playbook.json`.
