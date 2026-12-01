# Rejected movement repair

The previous per-turn repeat guard did not remember a rejected direction.
It could choose the same move again after cycling through units. Screen
changes could also be mistaken for successful movement.

Movement now checks the identified unit's coordinates and movement points.
A direction with no progress after 1.2 seconds is remembered for that unit
and directed map edge for the current and following turn. Routing avoids
those edges, exploration tries alternative keys, and a unit with no working
option skips its remaining turn. Foreign dialogs interrupt verification.
Movement spent without displacement (for example combat) still counts as
progress. The reverse edge and other units are not blocked; obstacles can
be reconsidered after two turns. If memory identification is unavailable,
the existing bounded screen-based fallback remains in effect.

This is independent of the particular reason the game rejected movement;
it does not assume that all moves must be diagonal or that a destination
square is permanently impassable.

Validation: all 179 tests pass, including no-progress rejection, repeat
suppression, alternate routing, map wrapping, temporary expiry, combat-like
movement expenditure, and popup interruption. Log: `build/movement-tests.log`.
Build: `dist-movement-guard/Civ Auto Player.exe`.
