# First learned city-defense experiment — October 27, 2026

The ten-worker desktop batch was stopped cleanly at the user's request. The server bot and live website were left running. A frozen logistic risk model was trained, evaluated on heldout recordings, and exercised in a bounded real-game shadow pilot. It predicts confirmed city capture; it does not change production, purchases, garrisons or reinforcement orders yet.

## What the stopped batch showed

- 49 attempts; 8525 completed native turns in total. Longest attempt: 428 turns. Largest observed empire: 5 cities.
- 12 confirmed defeats, 27 technical stops, and 10 user-stopped/censored games. Technical stops: 21 emissary stalls, five unstable unit selections, one production stall. These are not 27 additional defeats.
- One decoded city capture: Berlin, 500 AD, Surprise Attack. Seven decoded city losses, concentrated in three games. Some losses followed observations with two or three Phalanxes; garrison count alone is insufficient.
- Three campaign attack-order events, 29 reinforcement-arrival records, four verified production purchases (not necessarily deployed units), and 57 road-completion records. Event counts are not automatically distinct campaigns, roads or units.
- Detailed run inventory and city-loss table: `DESKTOP_DEFENSE_BATCH_20261027.md` and `build/stopped-defense-batch-analysis.json`.

## Training and evaluation

The model uses the established 21 tactical/own-empire features and training-only normalization, game balancing and class balancing. Weights are fitted from labeled observations. The alert threshold is selected only on historical validation games. It is a ranking score threshold, not a calibrated capture probability.

The new label builder uses actual native ticks when available, and reconstructs historical ticks from the decoded in-memory game year using the verified Civ calendar. Missing ticks remain missing; incomplete ten-tick windows and ambiguous disappearances are censored. No historical recording is edited. Historical reconstructed clocks are distinguished from directly recorded counters.

Frozen partition: 600 historical training games, 125 historical validation games, 172 heldout games. Previous test/validation reservations are preserved. All 49 attempts in the stopped batch remain evaluation-only; 48 have usable complete tactical windows. The batch did not train the model or select its threshold. The complete rebuilt tactical dataset has 240,493 city/tick windows and 271 distinct capture events, spread across all partitions.

On the stopped batch's 14,690 usable city/tick windows:

| Measure | Frozen learned model | Nearby-enemy alert proxy |
| --- | ---: | ---: |
| Captured-city events warned about | 5/7 | 7/7 |
| Positive city/tick windows warned about | 47/70 | 54/70 |
| False-alarm city/tick windows | 81 | 950 |
| Precision among alert windows | 36.7% | 5.4% |
| False-alarm share of safe windows | 0.55% | 6.50% |

All five detected capture events had an alert ten game ticks beforehand. The baseline proxy is simply a hostile attacker within three squares; it does not reproduce the whole existing defense controller. Adjacent windows overlap and the seven events come from only three games. Do not treat 14,690 rows as independent trials or the scores as probabilities. Confirmed captures are a subset of city losses: razed cities and unexplained disappearances are censored, not positive captures or safe examples. This model does not cover every way a city or civilization can be lost; verified destruction labels are a future extension.

The previous October 18 tactical model also warned about 5/7 losses, with 77 false-positive windows. Retraining therefore has not established a meaningful predictive improvement over the old model. The new contribution is consistent game-tick labels, a reproducible current evaluation, and a real runtime integration. The learned model is selective and misses two events the proxy caught. It must not replace existing emergency checks.

## Live integration

New optional CLI: `--defense-model PATH`. The frozen trial executable is `dist-learned-defense-shadow/Civ Auto Player.exe`. Existing stable desktop/worker packages and the server have not been promoted or replaced.

The model is validated and loaded once. Each canonical native-tick observation records city scores, feature values, alert flags, threshold, model SHA, tick and mode. Missing tactical data is unavailable, not an invented zero-enemy observation. Scores are deduplicated per native tick. The metadata and every prediction explicitly state `changes_game_actions: false`; there is no game-input path in the advisor.

One ordinary saved start ran 30 completed native ticks (2 → 32) through the frozen executable. It recorded 31 shadow observations including both endpoints, 31 city scores, 0 alerts and zero inference-unavailable events. This quiet early-game test validates integration; it does not validate threat detection or survival gains. It stopped at its exact boundary and is not left running. Positive threat-detection evidence comes from the heldout recordings above.

Validation: 577 regression tests, 37/37 screen fixtures, frozen-source bytecode checks, pinned model/executable hashes and runtime-versus-NumPy score parity (maximum difference 6.94e-18). Everything remains local; no uploads or automatic training loop were enabled.

## Next controlled step

Use the score to prioritize a limited pool of genuinely spare defenders among cities already eligible for reinforcement. Retain existing emergency rules, donor garrison minimums, project protections, recent-capture defense and unit identity checks. Compare that priority rule against the current ordering on matching saved starts containing real threats and spare defenders. Primary outcomes: city retention and reinforcement arrival; secondary costs: expansion, research and spending. Keep evaluation starts separate from training and report technical stops independently.

Model directory: `C:\Users\David\Downloads\CivAutoPlayer\models\learned-defense-20261027T184523Z`. Model SHA: `2bd528374209a0c2cf98dc615d16b86e043eb39dea94cb07cf3a0ee1e401a946`. Live pilot: `C:\Users\David\Downloads\CivAutoPlayer\comparisons\learned-defense-shadow-20261027T185052Z`. Receipt: `build/learned-defense-latest.json`.
