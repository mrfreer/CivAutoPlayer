# Project status — November 15, 2026

Since the November 2 status review ([PROJECT_STATUS_20261102.md](PROJECT_STATUS_20261102.md)), the project completed a cycle of campaign/production experiments, implemented three controller reliability fixes discovered during long-horizon testing, evaluated the combined build across 1,730 elapsed native turns of matched pre-founding gameplay with zero technical failures, and packaged and promoted the baseline (`20261115T170211Z`). Direct live coverage of `Unknown city.` cancellation remains missing; its recovery path has offline regression coverage.

## Summary of November 2–15 work and dispositions

| Area | Work completed | Validation evidence | Disposition |
|---|---|---|---|
| **Campaign & production features (Nov 2–11)** | Implemented attack-on-arrival (`CIV_ATTACK_ON_ARRIVAL`), escort coordination (`CIV_ESCORT_COORDINATION`), discretionary production reflection (`CIV_PRODUCTION_REFLECTION`), pre-founding start preparation (`tools/prepare_turn_zero_starts.py`), and standard 4-map paired validation (`tools/run_standard_validation.py`). | Validated in `comparisons/standard-validation-20261111T161802Z` (4 matched pre-founding starts, 150-turn horizon). | Retained in source; exercised in live validation. |
| **Capital growth experiment (`CIV_CAPITAL_GROWTH`, Nov 11–15)** | Added opt-in policy (`CIV_CAPITAL_GROWTH=1`) reserving the capital from routine Settler builds below size 5 so a secondary city handles expansion while the capital grows for science. | Initial Nov 11 run (`comparisons/capital-growth-20261111T230950Z`) exposed 3 controller bugs across 8 games. Re-tested cleanly on the fixed controller on Nov 15 (`comparisons/capital-growth-20261115T043102Z`, 225 turns/game): Baseline `A` (`CIV_CAPITAL_GROWTH=0`) survived 4/4 maps and reached higher or equal city/population totals on 3/4 maps vs. `B` (`3/4` survival). | **Not promoted** (`CIV_CAPITAL_GROWTH=0` remains default). See [CAPITAL_GROWTH_VALIDATION_20261115.md](CAPITAL_GROWTH_VALIDATION_20261115.md). |
| **Fix 1: Unit selection without visible cities (Nov 14)** | Added `memory_selection_verified_blink` in `unit_selection.py` and `civbot.py` so multiple same-type units with no visible city anchor resolve when the frame is stable, the unit marker blinks at `(7, 6)`, and the native memory selector agrees. | 50 focused unit tests + live validation across 10 games: **925** live `memory_selection_verified_blink` resolutions and **0** `unit_selection_unstable` stops. | **Promoted** in `20261115T170211Z`. See [UNIT_SELECTION_FIX_20261114.md](UNIT_SELECTION_FIX_20261114.md). |
| **Fix 2: Obscured city sprite fallback in `Find City` (Nov 14)** | Added `centered_label` in `city_viewport.py` and wired it into `civbot.py:open_city` so `Find City` verifies centered cities via their cyan label below tile `(7, 6)` when a unit sprite covers the city icon. | 40 focused unit tests + live validation: **3 saved `find_city_not_centered` diagnostics** across the 8 main games (Map 2/B: 1; Map 4/B: 2). These checks did not cause technical stops, but centering failures remain. Map 4/A saved none and expanded to 4 cities / 17 pop by T225 after switching off City Walls. Evidence paths are listed in [the validation report](CAPITAL_GROWTH_VALIDATION_20261115.md). | **Promoted** in `20261115T170211Z`. See [EXPANSION_CITY_ACCESS_FIX_20261114.md](EXPANSION_CITY_ACCESS_FIX_20261114.md). |
| **Fix 3: `Unknown city.` dialog recognition & recovery (Nov 14)** | Added `menus.unknown_city_dialog`, popup recognition in `civbot.Frame.has_popup`, and bounded Escape cancellation in `Bot.handle_unknown_city`. | **Offline verified; live recovery not directly exercised.** All 14 readiness/rejection tests passed on November 15. Ten live games had no readiness-timeout stops and no `find_city_rejected` events; the 39 general scene-change yields do not validate this specific cancellation path. | **Promoted** in `20261115T170211Z`, with a targeted live coverage gap. See [the evidence and pending test criteria](CAPITAL_GROWTH_VALIDATION_20261115.md). |

## Live validation results (November 15, 2026)

Full evidence directory: `comparisons/capital-growth-20261115T043102Z` (receipt: `build/capital-growth-latest.json`, detailed report: [CAPITAL_GROWTH_VALIDATION_20261115.md](CAPITAL_GROWTH_VALIDATION_20261115.md)).

- **Pre-launch verification:**
  - Single unrestricted full-suite test run in Python 3.13: **781 tests passed** (`build/capital-growth-full-tests.log`).
  - Frozen bytecode audit (`tools/run_quick_selection_comparison.py:audit`, updated in `tools/run_standard_validation.py` to include `menus` and `city_viewport`): **17/17** controller modules in `dist-capital-growth/Civ Auto Player.exe` matched source bytecode.
- **Pilot (2 games, 10 turns each):** Both arms founded Rome on turn 1 and reached the exact 10-turn horizon (`pilot_passed: true`).
- **Full comparison (4 matched pre-founding starts × 2 arms = 8 games, 225-turn horizon, 1,710 elapsed native turns):**
  - **0 technical failures** across all 8 games (7 reached `horizon` at turn 225; 1 ended in a verified `defeat` at turn 135).
  - By comparison, the November 11 run on the same 4 starts before the November 14 fixes suffered 3 technical failures (`unit_selection_unstable` on Maps 1 and 2; `unit_readiness_timeout` on Map 3) and a soft city-opening failure on Map 4 that left Arm A stuck on 1 city building City Walls until defeat at turn 176.

| Map | Arm A (`CIV_CAPITAL_GROWTH=0`) | Arm B (`CIV_CAPITAL_GROWTH=1`) |
|---|---|---|
| **Map 1** (`start-01`) | `horizon` (T225) — **4 cities, 18 pop**, Monarchy T112 (adopted T116) | `horizon` (T225) — **2 cities, 10 pop**, Monarchy T123 (adopted T124) |
| **Map 2** (`start-02`) | `horizon` (T225) — **3 cities, 16 pop**, Monarchy T73 (adopted T76) | `defeat` (T135) — 2 cities, 9 pop at T100, Monarchy T75 (adopted T76) |
| **Map 3** (`start-03`) | `horizon` (T225) — **2 cities, 13 pop**, Monarchy T82 (adopted T85) | `horizon` (T225) — **3 cities, 14 pop**, Monarchy T114 (adopted T116) |
| **Map 4** (`start-04`) | `horizon` (T225) — **4 cities, 17 pop**, Monarchy T163 (adopted T164) | `horizon` (T225) — **4 cities, 17 pop**, Monarchy T135 (adopted T136) |

## Packaged & promoted release (`20261115T170211Z`)

Both the bot executable and the worker launcher executable were rebuilt from verified current source, packaged via `build_worker_bundle.py`, checked via `Civ Worker.exe --check`, and promoted into the local release receipts (`server_deployed: false`):

- **Package folder:** `build/worker-package-20261115T170211Z/CivAutoPlayer` (`package-manifest.json` verified across all bundled files)
- **Windows archive:** `build/CivAutoPlayer-Windows-20261115T170211Z.zip` (`52,904,759` bytes, SHA-256 `f7d1aa86a99d2f3794325833e4e4353c387c51d71f4418e8454f4a993ff53fe3`)
- **Bot binary (`Civ Auto Player.exe`):** SHA-256 `f2425e91616552f2b159cc6ff69d92073c126936039e57ce7171433f8d35f9c2` (17/17 frozen modules verified against source; 781 regression tests passed)
- **Worker binary (`Civ Worker.exe`):** SHA-256 `465d786f665a452780766264c55e283905f9e0266374a0dda3fb2a17954fd46a` (`worker_agent`, `paired_comparison`, and `expansion_trial` frozen bytecode verified against source; `Package verified: 20261115T170211Z` logged in `build/capital-growth-worker-check.log`)
- **Promoted receipts:**
  - `build/roster-followthrough-candidate.json` (active receipt read by `Start Autoplay.ps1` and project launchers/tools)
  - `build/roster-followthrough-candidate-20261115T170211Z.json`
  - `build/nov14-fixes-candidate.json`
  - `build/worker-package-latest.json`
  - Previous October 28 receipt preserved at `build/roster-followthrough-candidate-20261028T193407Z.json`

