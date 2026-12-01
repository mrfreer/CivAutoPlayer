# BERZERKER

**RETIRED — November 19, 2026.** Removed from active source choices and future tournaments at the user's request. The launcher is disabled. Across 11 comparable maps it suffered eight defeats, scored 105.8 city-turns versus Standard's 260.5, and captured no enemy cities. Do not resume its pending jobs in the stopped tournament. Historical implementation, frozen binaries and results are retained. Old packaged binaries retain their original menus; rebuild and validate before distributing updated packages.

Evidence: `comparisons/profile-tournament-20261119T043947Z/REPORT.md`. The following describes the retired experiment.

Opt-in reckless land offense: every identified active combat unit marches toward the nearest reachable known rival city or unit, including peaceful rivals, without checking combat odds, reserving a home garrison, recruiting escorts, or assembling a campaign. Units explore when there is no known reachable target. Production picks attackers first (or combat-capable defenders when no attacker is available), ignoring support limits, defensive emergencies and routine expansion priorities. The initial Settler still founds the capital.

Treaty breaking requires a fresh verified order against the actual rival at the target tile. Wrong-unit, popup, menu-highlight and bounded recovery checks remain active. Civilians are not converted into attackers. This is a land-rush personality; it does not add naval invasion behavior or automatically wake every fortified unit in an old save. Fresh games are the intended trial.

Start/load a disposable game in DOSBox and reach its map, then run `Start BERZERKER.ps1` (150 turns by default; `-Turns 30` for a short trial). It runs the current Python source, so no existing packaged release is replaced. F12 stops the bot; clicking away pauses it. Alternatively use the source CLI with `--bot-profile berzerker`. The source worker menu includes BERZERKER, but previously packaged workers need rebuilding before offering it. It is excluded from Mixed and is never the default.

This experimental policy deliberately accepts losing undefended cities and overproducing units. No gameplay effectiveness claim is made before a bounded live comparison. Keep the validated baseline separate.

## November 16 retry

Built a separate candidate at `dist-berzerker/Civ Auto Player.exe`; its 13 audited controller/policy modules match the source. The 788-test regression run reported 22 sandbox socket errors and two screenshot timing failures. All 32 local HTTP tests passed in a permitted loopback-only run. Both timing tests were made independent of host OCR speed; the 19-test focused rerun and four controller timing tests passed. This is combined regression coverage, not a single green full-suite log.

One disposable Prince game completed 31 native turns before the 900-second watchdog stopped it (905 seconds including shutdown). Rome reached population 3, with five Militia and no city loss. Three production decisions explicitly used `berzerker_all_out_attack`, chose Militia over available civilian builds, and were verified in game memory. Earlier Militia left Rome unguarded to explore; the final snapshot shows four away from Rome and one in the city. There were zero BERZERKER attack-plan events, so live enemy engagement and treaty breaking remain unverified. The runner classifies the time-limited attempt as `wall_limit` / `technical_failure`; it did not reach the requested 60-turn horizon. This is not an effectiveness comparison.

Evidence: `build/berzerker-smoke-latest.json`, `build/berzerker-retry-audit.json`, and logs under `build/berzerker-smoke-20261117T020152Z`. To repeat this bounded isolated trial with the built candidate, run `python tools/run_berzerker_smoke.py` using the project Python environment.
