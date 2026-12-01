# Live validation of November 14 controller fixes and capital-growth policy

Run directory: `comparisons/capital-growth-20261115T043102Z`
Latest receipt: `build/capital-growth-latest.json`
Executable (`A.exe` and `B.exe`): `dist-capital-growth/Civ Auto Player.exe` (`f2425e91616552f2b159cc6ff69d92073c126936039e57ce7171433f8d35f9c2`)
Audit: 781 regression tests passed (`build/capital-growth-full-tests.log`), 17 frozen bytecode modules verified (including `civbot`, `menus`, and `city_viewport`).

Both arms share the same executable and hold all three November 14 controller reliability fixes constant (`CIV_ATTACK_ON_ARRIVAL=1`, `CIV_ESCORT_COORDINATION=1`, `CIV_PRODUCTION_REFLECTION=1`). Arm `A` runs `CIV_CAPITAL_GROWTH=0`; Arm `B` runs `CIV_CAPITAL_GROWTH=1`.

## Pilot (10 native turns on `start-01`)

| Arm | Outcome | Elapsed turns | Seconds | First city turn | Cities / Pop at T10 |
|---|---|---:|---:|---:|---|
| A | `horizon` (`turn_limit`) | 10 | 87.23 | 1 | 1 / 1 |
| B | `horizon` (`turn_limit`) | 10 | 79.12 | 1 | 1 / 1 |

## Four-map paired comparison (225-turn horizon)

| Map | Arm | `CIV_CAPITAL_GROWTH` | Outcome | Turns | First city | Monarchy (tech / adopt) | Gunpowder | T50 (cities / pop) | T100 (cities / pop) | T150 (cities / pop) | T225 (cities / pop) |
|---|---|---:|---|---:|---:|---|---|---|---|---|---|
| Map 1 | A | 0 | `horizon` | 225 | 1 | 112 / 116 | — | 1 / 4 | 2 / 6 | 2 / 9 | 4 / 18 |
| Map 1 | B | 1 | `horizon` | 225 | 1 | 123 / 124 | — | 1 / 4 | 2 / 6 | 2 / 9 | 2 / 10 |
| Map 2 | A | 0 | `horizon` | 225 | 1 | 73 / 76 | — | 2 / 4 | 3 / 13 | 3 / 16 | 3 / 16 |
| Map 2 | B | 1 | `defeat` | 135 | 1 | 75 / 76 | — | 1 / 4 | 2 / 9 | — | — |
| Map 3 | A | 0 | `horizon` | 225 | 1 | 82 / 84 | — | 2 / 4 | 2 / 7 | 2 / 10 | 2 / 13 |
| Map 3 | B | 1 | `horizon` | 225 | 1 | 114 / 116 | — | 2 / 4 | 2 / 6 | 3 / 13 | 3 / 14 |
| Map 4 | A | 0 | `horizon` | 225 | 1 | 163 / 164 | — | 1 / 4 | 3 / 5 | 4 / 13 | 4 / 17 |
| Map 4 | B | 1 | `horizon` | 225 | 1 | 135 / 136 | — | 1 / 4 | 2 / 5 | 3 / 9 | 4 / 17 |

## Validation of the November 14 reliability fixes

1. **Zero technical failures across all 10 games (1,730 total elapsed native turns: 1,710 main-game turns plus 20 pilot turns):**
   Whereas the November 11 run (`comparisons/capital-growth-20261111T230950Z`) lost Maps 1–3 to technical stops (`unit_selection_unstable` on Maps 1 and 2, `unit_readiness_timeout` on Map 3), all 8 main games and 2 pilot games in this run reached either the exact 225-turn horizon (7/8 main games) or a verified gameplay defeat (1/8 main games).
2. **No-city unit selection (`memory_selection_verified_blink`):**
   Exercised **925 times** in live gameplay across all 8 main games (Map 1: 28 in A, 1 in B; Map 2: 88 in A, 78 in B; Map 3: 198 in A, 94 in B; Map 4: 175 in A, 263 in B), with **0** `unit_selection_unstable` terminations.
3. **Obscured city sprite fallback in `Find City` (`centered_label`):**
   The eight main games saved **3 `find_city_not_centered` diagnostics**: one in Map 2 Arm B and two in Map 4 Arm B. These are failed centering checks, not necessarily three independent underlying incidents. No main game ended in a technical failure, but city-centering failures were not eliminated. On Map 4 Arm A—which previously remained stuck on City Walls and 1 city until defeat at turn 176—Rome switched production after City Walls (`Phalanx` at T79, `Settlers` at T82, `Granary` at T92, `Phalanx` at T111), expanded to **4 cities and 17 population**, and survived to turn 225. That arm saved no `find_city_not_centered` diagnostics.

   Evidence under the run directory:
   - `map-02/jobs/start-01-B/attempt/episodes/20261115T043353_a000d94b/diagnostics/234907_find_city_not_centered.png`
   - `map-04/jobs/start-01-B/attempt/episodes/20261115T052835_7d848568/diagnostics/003502_find_city_not_centered.png`
   - `map-04/jobs/start-01-B/attempt/episodes/20261115T052835_7d848568/diagnostics/003509_find_city_not_centered.png`
4. **`Unknown city.` dialog recognition & readiness yielding:**
   **Offline verified; direct live recovery coverage remains missing.** Zero `unit_readiness_timeout` failures occurred across all 8 main games, with 39 general `scene_changed` readiness yields. Across all 10 main/pilot games there were zero `find_city_rejected` events. The general yields do not demonstrate recognition or Escape cancellation of an `Unknown city.` dialog, and absence of rejection events does not establish that all Find City operations succeeded.

   The implementation is `menus.unknown_city_dialog`, recognized by `civbot.Frame.has_popup`, with cancellation in `Bot.handle_unknown_city`. The saved failure screenshot and mocked controller tests verify recognition, readiness yielding, one-shot Escape, bounded failure when the dialog persists, and preventing a city click after rejection. On November 15, all 14 tests in `test_readiness_unknown_city` and `test_unit_readiness` passed again (`build/unknown-city-coverage-review.log`). These are offline tests, not live cancellation evidence.

   To close the coverage gap, use an isolated copy of a saved game, verify a deliberately nonexistent city name, and capture the resulting native dialog. Require a `find_city_rejected` event, exactly one Escape, verified dialog departure, a fresh readable selector on return to the map, and no unintended unit orders. Save before/after screenshots and input/event records; retain any failure as a failure. The November 15 attempt to prepare this live test stopped before game launch because the Windows automation runtime could not initialize (`failed to write kernel assets: The system cannot find the path specified`). No live result is claimed.

## Strategy assessment: `CIV_CAPITAL_GROWTH`

With the same controller fixes present in both arms, **reserving the capital for growth (`CIV_CAPITAL_GROWTH=1`, Arm B) did not outperform the baseline (`CIV_CAPITAL_GROWTH=0`, Arm A) in this comparison**:

- **Survival:** Arm A survived to 225 turns on all 4 maps (4/4); Arm B survived on 3/4 maps and suffered a defeat at turn 135 on Map 2.
- **Expansion & Population at T225:**
  - Map 1: A reached **4 cities / 18 pop** vs. B **2 cities / 10 pop**.
  - Map 2: A reached **3 cities / 16 pop** (24 techs) vs. B defeated at T135 (2 cities / 9 pop at T100).
  - Map 3: B edged A slightly (**3 cities / 14 pop** vs. **2 cities / 13 pop**), though A reached Monarchy 32 turns earlier (T82 vs. T114).
  - Map 4: Both A and B tied at T225 (**4 cities / 17 pop**), with A ahead at T150 (4 cities / 13 pop vs. 3 cities / 9 pop) and B reaching Monarchy 28 turns earlier (T135 vs. T163).
- **Research (Monarchy):** Arm A discovered Monarchy earlier on 3 of the 4 maps (Map 1: T112 vs. T123; Map 2: T73 vs. T75; Map 3: T82 vs. T114), while Arm B was faster only on Map 4 (T135 vs. T163). Neither arm reached Gunpowder within 225 turns.

### Disposition

- **Promote / retain the three November 14 controller reliability fixes:** The combined build completed the comparison without technical stops. City-centering diagnostics remain, so this is evidence of improved reliability rather than elimination of every failure class.
- **Do not promote `CIV_CAPITAL_GROWTH=1`:** Keep `CIV_CAPITAL_GROWTH=0` as the default, since holding back capital Settlers slowed early multi-city expansion on Maps 1–2 without delivering a consistent science or population advantage.

## Packaged & Promoted Release (`20261115T170211Z`)

- **Package folder:** `build/worker-package-20261115T170211Z/CivAutoPlayer`
- **ZIP archive:** `build/CivAutoPlayer-Windows-20261115T170211Z.zip` (52,904,759 bytes; SHA-256 `f7d1aa86a99d2f3794325833e4e4353c387c51d71f4418e8454f4a993ff53fe3`)
- **Bot binary (`Civ Auto Player.exe`):** SHA-256 `f2425e91616552f2b159cc6ff69d92073c126936039e57ce7171433f8d35f9c2` (17/17 frozen bytecode modules matched source; 781/781 unit tests passed)
- **Worker binary (`Civ Worker.exe`):** SHA-256 `465d786f665a452780766264c55e283905f9e0266374a0dda3fb2a17954fd46a` (`worker_agent`, `paired_comparison`, `expansion_trial` frozen bytecode matched source; `--check` output: `Package verified: 20261115T170211Z`)
- **Promoted receipts (local only, `server_deployed: false`):**
  - `build/roster-followthrough-candidate.json`
  - `build/roster-followthrough-candidate-20261115T170211Z.json`
  - `build/nov14-fixes-candidate.json`
  - `build/worker-package-latest.json`


