# City roster and campaign repairs — October 28, 2026

Applied locally and selected for future desktop launches. Package version: **20261028T193407Z**. Bot SHA-256: `287c22ebe3f5cd26f9a253b367caf049a228c48f5ac43dfa3130038a9ab13a94`.

## Behavior changes

- Each decoded unit now records direct-memory versus cached-city-type provenance, last directly observed native turn, and cache age. A hidden cached unit at a city that no longer belongs to its civilization is invalidated. A later recapture cannot resurrect that invalid cache entry.
- Cached city units older than three native turns, or of unknown age, no longer establish defensive strength or campaign recruitment. The controller requests a verified city-roster visit, confirms the actual units, and closes the city without requesting a production change. Visits are throttled. Existing exact selected-unit input guards remain in force.
- Campaign target screening records rejection counts for peace/nonhostility, unknown land, cooldown, unverified garrison, strength, home guard, distance, and route. Economy-focused profiles record their economy-gate state. Attacker/escort waits record unit, position, reason, target, phase and consecutive turns, with duplicate same-turn messages suppressed.
- Rally changes record the old and new destination and the members that must follow it. Members obtain their orders from the same current rally. An assembling force with no member position/parked-state progress for eight turns withdraws through the existing bounded recovery/cooldown path; the existing total assembly budget remains. This does not force attacks through peace treaties or remove home-guard requirements.
- When support is full, an actively threatened city prefers available City Walls to optional economic infrastructure. Riot relief still has priority. A threatened, rioting city's invested project cannot veto its happiness response. Project safety uses only planning-usable defenders.

## Validation

- **660 regression tests passed**: `build/roster-followthrough-verified-tests.log`. A timing test now uses a simulated clock, matching its mocked sleeps, so host OCR load cannot consume its artificial polling budget. An earlier restricted run had localhost HTTP errors; the final run passed with local test networking available.
- **81/81 saved-screen cases passed**: `build/roster-followthrough-screen-audit.json`.
- Exact recorded Caesarea production context and options replayed against the prior frozen production module and the revised module: **MarketPlace → City Walls**. Evidence: `build/caesarea-production-replay-20261028.json`. This is a decision replay, not proof that Walls prevent the subsequent capture.
- Frozen bot code matches all audited source modules, including `gamestate`, `unit_roster`, `campaign`, `production`, `project_safety`, readiness and notice recovery.
- A single-arm frozen saved-game replay completed **six exact native turns**, native 200–206, with zero control failures and no inputs during readiness waits. It logged five campaign waits and a rally selection; escort activation was verified. Evidence: `build/roster-followthrough-replay-latest.json`, raw files in `comparisons/roster-followthrough-20261028T193336Z`.
- The live replay recorded **zero explicit stale-roster refresh visits**. Its unit observations contain the new provenance/age fields, while stale-cache aging, foreign-ownership invalidation, and production-neutral refresh requests have targeted regression coverage. More ordinary-game coverage is still needed for the complete live refresh path.
- Worker manifest, archive digest, required `ERROR.TXT`, and native worker `--check` passed. The prior package remains available. The live replay is finished.

## Local rollout and limits

`Start Autoplay.ps1`, `launch_attacking_12hour.py`, and `launch_fresh_two_cities.py` prefer `build/roster-followthrough-candidate.json`. The candidate points to `build/worker-package-20261028T193407Z/CivAutoPlayer`; the ZIP is `build/CivAutoPlayer-Windows-20261028T193407Z.zip`.

This release addresses observed planning/roster defects. It does not establish improved victory rate, city retention, capture rate, or speed. Conservative cache aging can add city inspections; measure that cost during the next bounded ordinary-game test. The six-turn fixture began with an existing nine-city empire and is not a fresh-game strategy comparison. No long batch was started, no model trained, and no server files or telemetry were uploaded.

Reproduce the release audit with `python tools/finalize_roster_followthrough.py`. Trace source findings in `CITY_LOSS_ATTACK_TRACE_20261028.md`.
