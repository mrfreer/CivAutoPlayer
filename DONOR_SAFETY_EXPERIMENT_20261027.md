# Donor-safety pilot — October 27, 2026

Hypothesis: checking the donor's remaining defensive strength against approaching hostile field units before a routine reinforcement departs will improve city retention.

A uses current reinforcement rules. B chooses the same destination using empty-first, nearest-first ordering, then withholds a routine new departure if hostile land combat units within six wrapped-map squares have aggregate attack strength greater than the dedicated guards' remaining defense strength. Existing veteran and fortified-defense multipliers are reused. Fortified/sentry foreign-city garrisons, peaceful civilizations, naval units and aircraft are excluded from this field-threat count. Terrain, walls, real movement paths and exact arrival times are not modeled; this is an experimental conservative proxy, not a combat probability.

Held units wait awake for the turn and are reconsidered next turn. They are not permanently fortified by this rule. Current static garrison minimums remain in both arms. The veto applies only to new routine weak-city reinforcement departures; campaigns, scouts, recent-capture security and committed journeys are shared and do not gain a new veto. Control records the same donor advice without acting on it. Missing donor state holds only in B and is counted separately.

Both arms use Science, the verified emissary repair, and identical production, research, economy, movement and defense settings. No defense model is loaded and learned destination ranking is off. This is a single rule experiment, not an ML-policy comparison.

Four games, two concurrent: two A/B pairs from the previously verified threatened-city start, paired bot seeds 9001 and 10001, with A/B and B/A execution order. Each run has a 30-native-tick limit from native turn 200 (1 AD). Repeats share the saved game RNG state; these are not four independent maps. The common start was prepared earlier by waking a genuine surplus Phalanx via ordinary city UI and saving normally. Original saves and all preparation evidence are preserved.

Preflight at Coventry: removing Phalanx #28 leaves dedicated guard defense strength 4.5; a nearby veteran Egyptian Knight contributes attack strength 6 within the fixed radius. B therefore has a real potential hold opportunity at the declared start. The rule and its six-square / strength-ratio-one constants were set before this check and were not tuned on experiment outcomes.

Primary endpoints: original cities retained at tick 30, Coventry retained, and observed ownership transfers/disappearances. Secondary endpoints: hold decisions, missing-state holds, reinforcement departures and arrivals, population/technology/gold, and harm to receiving cities. Endpoint retention does not prove continuous ownership. Missing cities are not automatically classified as destroyed. Technical failures are reported separately and incomplete pairs are not fair full-horizon comparisons.

Validation before launch: 597 regression tests, 38/38 screen checks, and exact frozen-source checks for ten modules. The test remains local and experimental. No long batch, model training, stable-release promotion, server update or telemetry upload was requested or performed.

Live receipt: `build/donor-safety-comparison-latest.json`.
Build audit: `build/donor-safety-audit.json` and the trial's `BUILD_AUDIT.json`.
Preflight: `build/donor-safety-preflight.json`.
Launcher: `tools/run_donor_safety_comparison.py`.
Protocol and preparation details are saved before launch in the trial folder. To stop the trial, create `STOP` in both `pair-01` and `pair-02`; each supervised runner stops its own game and retains results.
