# Learned reinforcement-priority pilot — October 27, 2026

The user authorized the first controlled test in which the trained capture-risk model influences reinforcement selection. This is a local, prepared saved-position experiment; it is not a new-game personality comparison or a stable-release promotion.

## Frozen comparison

- Four games: two A/B pairs from one verified threatened-city save. Two games run concurrently; each pair uses the same bot seed (9001 or 10001), with A/B and B/A execution order. Repeats share the game's saved RNG state and are not independent maps.
- Twenty completed native ticks per game, starting at native counter 200 (1 AD), with exact-boundary accounting. Science personality and all other strategy settings are shared.
- A retains empty-city-first, then nearest eligible weak city. B retains the same candidate set, ten-square range and empty-city priority, then ranks candidates by descending learned score, with distance and original ordering as tie-breaks. Existing assignments are followed through rather than redirected each tick.
- Missing features fall back to current ordering. Existing donor garrison checks, emergency defense, production/purchase rules, routes, campaign behavior and recent-capture security remain in force.
- Both arms load the same frozen model and log scores. The B arm explicitly records `reinforcement_priority_trial` and that its ranking can affect actions. No model weights or alert thresholds change during the experiment.

## Starting position and preparation

Original save: `C:/Users/David/Downloads/CIVILIZATION/CIVIL7.SVE`. Nine cities, hostile units near multiple cities, and a surplus Phalanx in Coventry. The candidate targets include empty London and Birmingham at the same geometric distance, with different model scores.

One surplus Phalanx (#28) was awakened through the ordinary city-roster UI and the game was saved through its normal Save menu. Both arms receive that exact common save. It was independently reloaded: native time, treasury, advances, city/unit counts, diplomacy and every decoded city attribute matched the original. One donor-city flag byte changed from 4 to 0 after the normal city visit; it is recorded explicitly. No live RAM, enemy strength, city production, resources or game time was edited.

The proposed quiet control was excluded after an additional unexposed city-record change appeared on reload. The final experiment instead repeats the verified real-threat position. Partial save copies and the initial legacy one-city startup rejection were caught before gameplay and retained as preparation/preflight evidence; they are not strategy results. The comparison's multi-city validation now specifically requires at least three cities for this rule while preserving other experiments' startup requirements.

## Evidence and interpretation

Primary mechanism: eligible target choices, choices that differ from current ordering, and actual reinforcement arrivals. Record ownership transfers, final population/technology/gold and technical interruptions separately. A departure/order is not an arrival. Capture observations do not cover every destruction or unexplained disappearance. A short result from one position cannot establish a general survival advantage.

The corrected build passed 583 regression tests and 37/37 screen fixtures. Structural frozen-source checks passed for all ten audited modules. Both initial games loaded successfully at 1 AD; final outcomes were not yet available when this launch note was written.

The original shadow experiment remains documented in `LEARNED_CITY_DEFENSE_20261027.md`. Model SHA: `2bd528374209a0c2cf98dc615d16b86e043eb39dea94cb07cf3a0ee1e401a946`. Trial bot SHA: `5b35b68b4274dc1f0e6f4d22438af03fe9db42ed1ba4a414fac03b3af48b2f80`.

Current trial root: `comparisons/learned-defense-priority-20261027T192609Z`.
Receipt and eventual reports: `build/defense-priority-comparison-latest.json`.
Frozen source/build audit: `build/defense-priority-audit.json` and the trial's `BUILD_AUDIT.json`.
Starting-save verification: `build/defense-priority-starts-latest.json`.
Launcher: `tools/run_defense_priority_comparison.py`.

Everything stays local. The server bot/live website and stable desktop worker package were not changed. Each paired folder has a `TELEMETRY_LOCAL_ONLY` marker. To stop this pilot, create a `STOP` file in both `map-01` and `map-02` folders; the existing supervised runner stops its own processes and retains all records.
