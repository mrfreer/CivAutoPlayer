# Recurring land and sea exploration

The old scout code was not literally a one-time check, but exploration depended
on an awake unit reaching the scout branch. Fortified spares could remain idle,
the builder/science production preferences could precede scouts, and assigned
Cavalry scouts entered the attacker branch first. Every ship was sent straight
to Sentry. Those gaps made exploration unreliable or absent.

## New shared policy

- Review observed geography every turn and after discoveries. Refresh the scout
  roster, replace dead or inactive field scouts, and wake spare city units through
  the verified city roster. Required home and captured-city guards remain protected.
- Classify reachable land as unknown, pending, temporarily blocked, or complete.
  Completion requires no unknown neighbors of any known land square connected to
  own cities or ground scouts. Failed routes, cooldowns, missing scouts and foreign
  blockers do not prove completion. New shore landings can reopen the land goal.
- Preserve assigned explorers in all personalities, including military profiles.
  Route assigned Cavalry and other scouts before ordinary attacker dispatch.
  After immediate defense and early founder obligations, audited scout/ship demand
  precedes optional personality infrastructure, subject to unit-support limits.
- When land is exhausted or blocked and sea frontiers remain, prioritize Map Making
  and Navigation research. Request a suitable ship from a coastal city when its
  water region is not already served by a capable ship or ship under construction.
  An old coastal Trireme does not suppress demand for an ocean-capable hull.
- Run an explicit boarding mission with one spare scout initially: rendezvous at
  a port, move the ship just offshore, walk the scout aboard, verify shared movement,
  approach an unoccupied known shore frontier, Unload, verify the landing, and
  release the scout to resume land exploration. Respect rejected-route backoff.
  Boarding requests, observed boarding and observed landing are separate events.

## Ship differences

| Hull | Advance | Base squares per turn | Troop capacity | Exploration route |
|---|---|---:|---:|---|
| Trireme | Map Making | 3 | 2 | Stay next to known land on every step |
| Sail | Navigation | 3 | 3 | Open-ocean routes allowed |
| Frigate | Magnetism | 3 | 4 | Open-ocean routes allowed |
| Transport | Industrialization | 4 | 8 | Open-ocean routes allowed |

Base movement and capacity were checked against the installed game's own unit
records (offsets 16 and 28); the small reference fixture is
`tests/fixtures/naval_unit_profile.json`. The original manual documents naval
loading, Unload, and the Trireme's risk when ending a turn away from land:
https://oldgamesdownload.com/manual/sid-meier-s-civilization-dos-mac-windows-manual-english/

The early-ship route is deliberately conservative: it does not attempt an offshore
excursion followed by a same-turn return, and stays coastal even with a Lighthouse.
The controller observes actual remaining moves, allowing native movement bonuses.
Later ships have no fixed voyage-distance cap; their speed limits each turn.
One scout per mission is a policy limit, distinct from each ship's full capacity.
Warships without ground-transport capability are not treated as troop carriers.

## Validation and limits

- 492 regression tests passed, covering repeated staffing, dead and inactive scouts,
  Cavalry dispatch, guard retention, frontier exhaustion/reopening, ship routes,
  rejected edges and the boarding/unloading/landing state sequence.
- The frozen executable passed all 20 existing screenshot checks.
- Native disposable-save tests verified boarding, shared movement, Unload selection
  and landing for a Trireme and a Sail. Fixture units were staged in copied saves;
  these are mechanism checks, not ordinary-game exploration or strategy results.
- A ten-turn packaged smoke test checks that exploration reviews recur across
  successive turns. Evidence: `build/recurring-exploration-smoke-latest.json`.

No long test, deployment, telemetry upload or model training was started. The
existing engine divide-by-zero issue is outside this exploration change.
