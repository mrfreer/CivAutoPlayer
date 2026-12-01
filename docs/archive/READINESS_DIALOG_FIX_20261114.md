# Readiness timeout caused by an unrecognized Find City rejection

Scope: priority 2, map 3 / arm A in `comparisons/capital-growth-20261111T230950Z`, episode `20261111T235048_9ff7f873`.

At elapsed turn 122 (native 123), `191441_unit_readiness_timeout.png` shows the exact title `Unknown city.` and the entry `Caesarea`. The map and a readable Militia panel remain visible behind this white overlay. Readiness events repeatedly record `selector_transition`, with raw selector `ffff6cf00100` (invalid owner, displayed/cursor disagreement), until the 30-second deadline. The preceding log records `find_city_not_centered`.

The observed failure is a scene-classification error: the rejected Find City overlay was not recognized as a popup, so the controller waited for a playable unit selector while the dialog remained open. This evidence does not establish why the game rejected the city lookup. The deadline itself remains unchanged.

Changes:

- Recognize the rejection only with its exact title, white heading background and intact input border.
- Classify it as a popup, making the readiness gate yield without unit input.
- Handle it before ordinary step processing and inside the Find City departure loop. Cancel once with Escape, clear stale selection/readiness state, and observe up to ten times for departure.
- Stop with `unknown_city_cancel_stalled` if the same dialog remains. A rejected lookup returns failure and never proceeds to click a presumed city location.

The original screenshot is retained at `tests/fixtures/readiness_unknown_city.png`. Regression tests cover real-screen recognition, yielding from readiness, broken-border/title rejection, one-shot cancellation, bounded failure, and lookup failure without a city click. Initial focused suite: 78 tests passed; the added lookup test also passed in the five-test screenshot suite.

Full discovery ran 777 tests: 752 passed, three mocked step fixtures lacked the new handler mock, and 22 HTTP checks were blocked by sandbox socket permissions. The fixtures were updated to mock the new handler alongside their existing dialog mocks. All 38 tests in the affected recording/government modules plus readiness and the new screenshot suite then passed. All 32 tests in the verified loopback-only HTTP modules passed on the approved scoped rerun. No persistent failure remains in these checks; this was not a single clean full-suite execution. Logs: `build/readiness-dialog-full-tests.log`, `build/readiness-dialog-recheck.log`, and `build/readiness-dialog-local-http-tests.log`.

This change has not been rebuilt into an executable or validated in a live game. Offline tests establish recognition and controller routing, not that Escape succeeds in the original running game.
