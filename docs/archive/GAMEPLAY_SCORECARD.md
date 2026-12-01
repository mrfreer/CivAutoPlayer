# Gameplay scorecard

`tools/gameplay_scorecard.py` evaluates gameplay independently of simulation speed. It reads existing native-clock observations; it sends no game input and changes no bot policy.

The primary expansion metric is **city-turns through elapsed native turn 200**: sum the number of owned cities in the first periodic snapshot at each elapsed native tick 0 through 199. The snapshot at tick 200 supplies the endpoint metrics. Earlier founding and longer retention increase the score. This is a boundary-sampled metric, not exact measurement of every within-turn ownership change.

Record survival, population (summed city sizes), technology count/gains, disorder city-turns, and ownership/corroborated-conquest evidence alongside it. Retained captures are identified by the existing ownership tracker; issued attack orders are not successful captures. Technology gains include huts, diplomacy and other sources, not solely research.

Missing native ticks are not interpolated. The official city-turn score is null if observations are incomplete, the native clock is inconsistent, the endpoint is nonexact, or the game has a technical/unknown/interrupted ending. A partial sum is retained for diagnosis and must not rank incomplete games. Confirmed defeat assigns zero city utility from the defeat tick through the remaining horizon; gaps before defeat still invalidate the score. Technical failure rates must be reported across all attempts, including those excluded from gameplay comparisons.

No weighted composite score is used. City-turns can reward weak settlements, so population, technology and survival remain safeguards. Scores at different horizons or starting positions are not directly interchangeable. Pairwise comparisons require matching save/map, loaded-state fingerprint, bot seed, build, assets, glyph dictionary, emulator settings and personality.

## Initial controlled pilot

- Two ordinary archived one-city starts at native turn 2; 200 elapsed native turns per game.
- Four games, two concurrent desktop workers; each worker runs both arms serially.
- A restores the previous production ordering; B enables existing `early_four_cities_v2` founding priority. Both use Surprise Attack and the same verified October 28 roster-followthrough executable.
- A/B order on map 1; B/A on map 2. Paired bot seeds 23001 and 23002. Later game trajectories are not deterministic.
- Primary: higher city-turns. Safeguards: no survival regression and no greater than 10% population or technology-count regression at observed turns 100 and 200. A defeat at a checkpoint is explicitly labeled, not assigned a fictitious technology count.
- Both valid matched pairs must improve city-turns and pass safeguards for this exploratory pilot to pass. Two familiar maps are not an independent holdout or statistical proof.
- Per-game cap: 90 minutes; native-progress watchdog: five minutes. No automatic retries of technical failures. Maximum planned wall time about three hours with two workers, plus cleanup.
- Normal input timing and OCR behavior; no menu-cache speed experiment. No server changes, uploads, model training or automatic production promotion.

The launcher freezes controller and evaluator source files in the experiment directory. The latest session is in `build/gameplay-scorecard-pilot-latest.json`. Its `output` points to the run directory with `protocol.json`, `session.json`, and per-map plans, raw episodes and scorecards. On completion the launcher writes `REPORT.md` automatically. To stop only this pilot, create `STOP` in that root directory.

To evaluate a completed comparison manually:

```powershell
python tools/gameplay_scorecard.py comparisons/EXPERIMENT/map-01 --horizon 200
```

Validation: 38 focused tests passed, covering expansion timing, missing/duplicate observations, confirmed defeat, technical censoring, native clocks, paired input checks and comparison regression tests. The frozen executable's expansion policy, production and trial modules were compared with current source and matched. A preliminary application to older October 27 recordings found one incomplete pair and another with 14 additional city-turns but a failed population/technology safeguard; neither establishes a successful policy.
