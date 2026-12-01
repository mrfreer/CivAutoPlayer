# Capture defense trial — October 24, 2026

The previous overnight batch confirmed that city capture is possible, but retaining
the city needs explicit support. Eretria disappeared shortly after its capture;
its only decoded defender was a Catapult. Carthage was a recapture of an old Roman
city, retained for about 296 turns before falling to stronger enemy units.

## Change under evaluation

- All profiles recognize an observed foreign-to-own city ownership transition.
  Founding a new city does not trigger this capture policy.
- For 20 turns after capture, retain dedicated defensive units and request at least
  two guards, with the existing nearby-threat calculation able to request three.
  Catapults do not count as dedicated guards.
- Reassign nearby spare defenders to captured cities, protect them from campaign
  recruitment and exploration, and wake parked donors through the verified city roster.
  Donor cities retain their required guards; quiet noncapital donors retain at least one.
- Prioritize defender production and emergency purchases in underguarded captured
  cities and threatened cities with no dedicated guards. Do not purchase during riots.
- Try available defensive units from strongest to weakest using the actual Buy
  dialog quote and treasury. No arbitrary gold reserve; never confirm an unaffordable
  or unreadable quote. If no option is affordable, leave the strongest defender building.
- Verify the treasury debit and production shield increase. A funded build is logged
  separately from a deployed defender, which still needs an observed unit.

## Validation

- 470 regression tests passed, including capture versus founding, donor retention,
  routing priority, affordability and treasury verification.
- Frozen executable passed all 17 existing screenshot recognition checks.
- Package manifest and worker self-check passed.
- Native disposable-save purchase: Coventry, Phalanx quoted at 31 gold; treasury
  684 → 653 and production shields increased. This checks the mechanism, not strategy.
- Immutable Windows package version: `20261024T173543Z`.
- Bot SHA-256: `3d1103d000fc103eb3ab1fe5c67acfb98ea63fc4efe1505cda79bbc6f69249c5`.

## Long test

Twelve independent fresh Prince games for twelve hours, with automatic restarts:
three Army Aggressive, three Surprise Attack, two Builder, two Balanced, two Science.
The batch controller holds Windows awake while running and has memory/disk reserve
stops. All records remain local; no website uploads or model training.

The active session and exact deadline are in `build/attacking-12hour-session.json`.
This is an operational soak on independent maps, not a matched causal comparison.
Measure actual ownership captures, guard arrival, purchases, city retention and
subsequent losses. More attack orders alone do not establish improvement.
