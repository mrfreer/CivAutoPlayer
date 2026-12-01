# Bounded unit recovery — October 20, 2026

The bot tracks unchanged visits by civilization, unit ID and unit type. After
four visits without a change in turn, location, remaining movement or orders,
it clears that unit's stale assignment and attempts to park it.

- Military units use Fortify; Settlers and other units use Sentry. In Civ I,
  F orders Settlers to build a fortress, so it is not a safe generic fallback.
- The bot checks the map, popup state and selected unit before sending orders.
- Recovery is confirmed from game memory, never from blinking screen pixels.
- If parking does nothing, it tries Space (no orders) once. If neither command
  works, it saves diagnostics and ends the attempt with `unit_recovery_failed`.
  Repeatedly deferred verification is also bounded.
- Units are never automatically disbanded by this recovery policy.

Recovery events are recorded as `unit_loop_recovery`, with the action, unit,
verification result and reason. Episodes identify policy `bounded_park_v1`.
Parked Settlers are excluded from promised founder counts.

Validation: 306 unit/regression tests passed; frozen executable passed all
7 saved-screen cases; packaged worker passed its native `--check`.
Live effectiveness remains to be measured in subsequent games. This change
does not address production-menu loops or end-of-game screen classification.

Release package: `20261020T170157Z`.
