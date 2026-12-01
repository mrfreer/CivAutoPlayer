# Early expansion policy — October 19, 2026

All personalities now prioritize establishing their first four cities. This is
an early milestone, not an empire size limit: the existing broader expansion
target remains in effect afterward.

A quiet city of size two or larger with one current defender, spare unit support,
and available legal sites chooses a founder before a second optional defender,
scouts, research buildings, wonders or offensive units. Nearby threats, disorder,
an empty garrison and obsolete defense retain their existing priority. Existing
city spacing and site verification remain in force.

The early milestone counts both living founders and Settlers queued in other
cities. Settlers assigned to roads or land improvement do not count as promised
new cities. Before the fourth city, the road policy reserves an available founder
when no other Settler is already assigned to a city site.

Production reviews now revisit uninvested choices every ten turns when early
expansion is possible, rather than waiting indefinitely for the current choice
to finish. These reviews do not discard invested shields. Existing wonder and
building protection is preserved. A review records an expansion_review event;
it does not itself prove a Settler was selected or a city was founded.

Recorded episode metadata identifies expansion_policy=early_four_cities_v1.
Older frozen experiments and the ongoing desktop 12-hour batch retain their
original executables. This change prepares the next desktop batch; it does not
retroactively change the current endurance test or publish a server update.

Validation: all 285 regression tests passed on the final source; the frozen bot
passed all seven saved-screen recognition checks and the new portable worker
package passed its native --check. Package version: 20261020T011807Z. The desktop
maintenance executable and latest local worker ZIP now contain this policy.
The previous executable is retained in build/bot-before-early-expansion.exe.
No new live-game outcome is claimed. Evaluate city counts
at turns 50/100/200, founder losses, disorder, and survival on matched starts.
