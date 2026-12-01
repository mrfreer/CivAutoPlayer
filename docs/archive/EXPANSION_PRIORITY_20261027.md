# Founding cities before optional armies and wonders

The four fresh games founded at most 1, 1, 5 and 1 cities. No cities were
captured. Inspection of the actual production contexts exposed two policy
problems: aggressive opening/campaign production and first-scout production
preceded an eligible early founder, and size-one capitals could fall back to
starting a wonder while waiting to grow. Invested-project protection then
prevented reconsideration as population grew.

In attempt 1, Rome selected Colossus at reported turn 16 while size one,
with two supported units at its support cap. It remained on production code
229 through native turn 400. Attempt 4 selected Colossus at reported turn 11,
also while size one and at its support cap. This identifies real production
delays; it does not establish that every one-city result had the same cause.

## Source change: early_four_cities_v2

- In every personality, an eligible founder for the first four cities comes
  after emergency defense, disorder and a current garrison, and before optional
  scout, opening attacker or campaign replenishment production.
- Below four cities, new production choices exclude the long-project entries
  in production.WONDERS whenever an ordinary alternative is recognized. This
  applies even while a city is too small or too support-constrained to build a
  founder. It avoids starting the project that later becomes protected.
- Current population, support, available-site and existing/queued-founder
  checks remain in force. Four cities is an early milestone, not a maximum.
- Already-invested projects and the zero-investment review condition remain
  protected. No unverified shield-preserving unit-switch assumption was added.
  Revisiting invested unit builds on growth is a separate possible refinement.

## Verification and limits

tools/audit_expansion_priority.py replays 43 recorded production contexts from
the four games. Seven decisions change: both Colossus starts become ordinary
builds, two Pyramids choices become City Walls, and three optional military
choices become Settlers. Raw evidence is in
build/expansion-priority-v2-replay.json. Replaying recorded decisions cannot
predict the future city counts after a changed decision.

All 606 regression tests passed, including 53 focused production, expansion,
scout, personality and project-protection tests. Regression evidence:
build/expansion-priority-v2-tests-final.log. The initial
full-suite attempt was blocked by sandbox localhost socket restrictions in 22
network tests; the final run enables those local test sockets.

This is a source-policy change. The frozen Windows package and remote server
remain on their existing versions. No live games were launched for this change,
and no improvement in city counts has yet been measured.

For the next controlled comparison, use matched starts and report founded
cities at native turns 50, 100 and 200, first post-capital Settler completion,
second-city founding time, founder losses, defeats and technical failures.
Count founding separately from capturing cities; do not treat queued Settlers
as successful expansion or pool differently censored game lengths.
