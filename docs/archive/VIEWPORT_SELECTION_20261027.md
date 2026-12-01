# Reusing map alignment across selected units

The first identity-reuse trial was not faster: the later game made nine quick
reads but invalidated its exact-unit lease on 36 unit changes. This experiment
changes that one restriction. The candidate can retain the verified viewport
alignment while freshly identifying a different selected unit.

The lease still expires after ten seconds and on native-turn, civilization,
roster, city-anchor, dialog or viewport changes. Quick hits do not extend its
lifetime. It never carries the previous unit ID into an order: fresh memory
selectors and a matching type/home/movement panel must identify the current
eligible unit. Two screen/memory samples must agree, and the immediate input
guard checks the newly selected exact ID and roster before sending an order.
Uncertainty falls back to the existing full identification burst. Normal key
timing, strategy and DOSBox settings remain shared by both arms.

All 628 regression tests passed. New cases cover identical stacked units,
different selected unit types, unreadable selectors, units outside the cached
view, ineligible units, changing selectors during verification, and a selector
switch immediately before an order. The frozen candidate was checked against
ten source modules before launch.

Four local games use the previous two ordinary saved positions: early capital,
30 native ticks per arm; later multi-city position, 10 per arm. Two workers,
counterbalanced A/B and B/A execution order. A uses normal full identification;
B enables cross-unit alignment reuse. Both arms use the same candidate build,
Surprise Attack personality, founding-priority-v2 policy, normal input timing,
paired saves/maps/seeds/glyphs, and 10,000 DOSBox cycles.

Primary measurements are active seconds per native tick, full identification
bursts, total quick reads and cross-unit quick reads. Also inspect fallback
reasons, selection retries, immediate input rejections, control errors,
unverified actions, exact horizons and technical failures. Failed pairs are
censored; differing trajectories and action counts confound speed attribution.
Zero rejection events alone does not prove zero wrong-unit actions.

Session and eventual results: build/viewport-selection-comparison-latest.json.
The experiment has a 20-minute per-game wall cap, five-minute native-progress
watchdog and a root STOP file that stops both workers. Records stay local.
There is no automatic release promotion or remote-server deployment.
