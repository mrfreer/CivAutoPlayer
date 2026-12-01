# Surprise Attack Bot

New explicit profile: `surprise-attack`, displayed as **Surprise Attack Bot**.
The existing profiles continue to cancel treaty-breaking movement. The normal
four-profile mixed worker pool is unchanged.

## Experimental policy

The new personality uses Army Aggressive production, research, campaign launch
and retreat thresholds, scout reassignment, and protected home guards. It can
add a peaceful rival to its campaign targets when an explored rival city lies
within six tiles of an existing offensive unit with attack strength at least
three and movement available.

On an eligible opportunity it rolls a seeded 20% authorization chance. Repeated
planner calls do not reroll. At most one opportunity is rolled per 40 observed
turns, and at most one peaceful rival is authorized at once. Authorization lasts
20 turns. Combat screening still applies: authorization is permission to attempt
an attack, not a guarantee of launching or capturing anything.

A treaty-break popup is confirmed only for this profile and a current, identified
offensive-unit order aimed at the authorized rival. It rechecks the unit's origin,
target ownership, movement, treaty and authorization, reads both named menu rows,
and uses the existing highlight-verifying menu selector. Civilians, stale orders,
ambiguous stacks, unknown menus and expired authorizations cannot use this path.

This is random exploration of a strategy, not a learned policy. The 20% chance,
40-turn reconsideration interval and 20-turn window are initial experimental
settings. Authorization probability is not capture probability.

## Evidence and comparison

Logs distinguish `surprise_attack_opportunity` (including seed, roll and decision),
`surprise_treaty_break_order` (menu input, not confirmed combat), existing attack
orders, and observed city captures. No live treaty break or performance improvement
has been demonstrated in this release yet.

All 448 regression tests passed. New tests cover reproducibility, no rerolls,
authorization expiry, preservation of other profiles' peace rules, known-city and
attacker eligibility, treaty popup context checks, and worker availability. The
new executable passed all 16 offline screen checks; the frozen worker's help
lists the profile in both ordinary and comparison choices.

Compare Army Aggressive against Surprise Attack from matching saved starts using
the same executable, seeds and inputs. Track cities captured **and held**, cities
lost, population, technology, survival and technical failures. Extra attacks alone
are not a success metric. Civ's internal random seed remains uncontrolled, and a
small pilot cannot establish a general advantage.

## Local release

Package: `build/CivAutoPlayer-Windows-20261023T193648Z.zip`.
Choose option **7** in the worker, run **Start Surprise Attack Bot.cmd**, or select
`surprise-attack` as the candidate in a controlled comparison. The local prepared
comparison is recorded in `build/surprise-attack-comparison-session.json`; it has
not started any games. The latest worker receipt includes the new executable and
the earlier failed-route and memory-identification changes.

No remote deployment or telemetry transfer was performed. The server source
accepts the new profile, but that source update has not been deployed to the
Droplet. Remote acceptance of this profile's recordings therefore remains pending;
the local saved-start evaluation path does not upload them.
