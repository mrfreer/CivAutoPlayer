# Rome's Pyramids interruption — October 18, 2026

Run: `batches/parallel-test-20261018-081812`, episode
`20261018T121815_45e32eda`. This is an audit; no strategy code changed here.

## Recorded sequence

| Local time | Turn/year | Evidence |
|---|---|---|
| 08:22:46 | Around turn 86 | Production policy chose Pyramids with two Phalanxes stationed in Rome. |
| 08:23:07 | 109 / 1840 BC | Pyramids production code 231, 91 shields; both Phalanxes fortified. |
| 08:23:08 | 110 / 1820 BC | Pyramids bank 95 shields. Rome at (60,24); Legion at (62,26), Sail at (62,27). Both Phalanxes still present and fortified in the periodic observation. |
| 08:23:08 | 110 | `THREAT: Rome has 2 defenders (want 3); enemies near: Barbarians Legion, Barbarians Sail - switching it to a defender`. |
| 08:23:14–16 | 110 | Decision d11 forced Phalanx using `safety_rule`. Production code 2 verified. |
| 08:23:17 | 111 / 1800 BC | Bank reads 79 shields, current build Phalanx. The bot calls the shield decrease a finished build and opens production again. |
| 08:23:25–27 | 111 | Decision d12 chooses Phalanx again using normal rules. Decision observation's bank reads zero; production code 2 verified. |

The Pyramids were abandoned with 95 shields invested. The observed bank
subsequently went 95 → 79 → 0. These records do not independently establish
how much was spent on units, discarded by game rules, or affected by the
city-screen transition. Do not label all 95 shields as an immediately applied
switch penalty. They do establish an interruption and loss of wonder progress.

## Why the policy did this

1. `threats()` counts every hostile non-civilian with positive attack within
   three tiles. This includes the nearby Sail as well as the Legion.
2. `city_need()` uses `min(3, max(base, 1 + len(near)))`. Two nearby entries
   demand three defenders, regardless of their relative strength, fortified
   defenders, terrain, or the difference between a ship and a landed threat.
3. `protect_project()` protects an invested non-unit project only when
   `not nearby`. A single nearby enemy removes protection, regardless of
   shield investment or existing garrison adequacy.
4. The forced-defender branch then bypasses normal production priorities.
   This is a hand-written rule, not the city-danger ML model or new mobile
   reserve policy. The ML model is offline.
5. Any shield decrease is currently classified as production finishing. The
   follow-up production review does not distinguish a genuine completion
   from a deliberate switch or other shield-bank change, and it can choose
   the already-selected item again.

There is another observation inconsistency: opening the production menu
briefly reduced the decoded garrison from two Phalanxes to one, before it
returned to two next turn. This happened after the emergency decision was
triggered, so it did not cause the original switch. It limits confidence in
subsequent unit-loss/upkeep interpretations.

## Appropriate repair

Protect invested projects by default. Permit an override only for a clear
city-survival emergency assessed against the actual local defenders and
imminent enemy capability, with an explicit reason and invested-shield cost
logged. Separate ship/landing threats from landed combat units instead of
counting every hostile unit equally. Keep adequate defenders in place and
use the mobile reserve or reinforcement options when available.

Track production-code changes and bank changes together: a deliberate
switch must not be mistaken for completion on the next observation. If
the desired production already matches the current production, close the
menu without reconfirming it. Add the exact two-Phalanx / Legion-plus-Sail /
95-shield Pyramids state as a regression case before releasing a repair.

This audit does not claim the two Phalanxes were certain to win or that
another defender could never be justified. It shows the bot made an
expensive decision from a coarse unit-count rule without evaluating the
tradeoff the user observed.
