# Early expansion: restore access to cities whose sprites are obscured

Priority 3 investigation found multiple contributing constraints, including support-budget exclusions in map 3 and failed city-production visits in map 4. This change addresses the latter, a directly reproducible controller failure. It does not claim to solve every cause of slow expansion.

Evidence: `comparisons/capital-growth-20261111T230950Z/map-04/jobs/start-01-A/attempt`, episode `20261112T003918_876af36b`. Rome selected City Walls at native turn 11 while size one. At native turn 45 the observations first show the walls building bit set. Subsequent observations and repeated stale-build review messages show the city remaining on production code 248. The last observation is native turn 177 with one city. The log contains only one explicit Rome build selection. These observations establish that repeated production-review attempts did not result in a new recorded build selection; they do not identify every cause of the final defeat.

The saved `194345_find_city_not_centered.png` shows Rome centered at tile (7,6), with its name visible but its sprite obscured. Existing `is_city_tile(7,6)` returns false. The alternate viewport method requires at least two visible city anchors, so this view cannot satisfy it either.

Added a narrow fallback for Find City: read the exact complete cyan city name below the center tile, require its text midpoint within that tile, and reject unreadable, clipped, missing, wrong or neighboring names. The existing opened-city roster-title check remains mandatory. There is no change to Settler priorities, city spacing, garrison policy or support limits.

Regression fixture: `tests/fixtures/expansion_rome_obscured.png`. Tests reproduce the old sprite rejection, verify the new label match, reject wrong/missing/shifted names, and exercise `open_city` through a verified correct-city opening and a wrong-city rejection. Forty focused tests passed. Full-suite log: `build/expansion-city-access-full.log`.

Status: source fix with offline regression coverage. No executable rebuilt/promoted and no live game launched. A live run must verify that the click opens Rome, production changes successfully, a Settler completes, and another city is founded; improved expansion speed remains unproven. Whole-game validation should follow `TESTING_STANDARD.md` with the earlier reliability fixes held constant in both arms.
