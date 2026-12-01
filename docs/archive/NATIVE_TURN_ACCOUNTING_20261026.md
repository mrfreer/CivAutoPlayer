# Native turn accounting — October 26, 2026

The desktop bot and worker now use the game's native turn counter. The original controller counted distinct OCR dates, which missed skipped observations, could count inconsistent readings, and excluded one-digit AD years. Native ticks advance independently of calendar spacing.

## Behavior

- A saved game begins at zero elapsed turns relative to its loaded native counter. Internal event `turn` remains one-based; `completed_turns`, heartbeat `turns`, and `game_clock.elapsed_turns` count completed native ticks.
- Routes, cooldowns, recruitment and campaign timers retain their existing `len(turns_seen)` interface, now backed by elapsed native ticks plus one.
- Repeated screen reads do not add turns. Skipped native ticks are counted but missing observations are not invented.
- The supported unit/technology-table fingerprint and native counter/year consistency validate the layout. Unavailable or regressing clocks stop inputs rather than falling back to OCR counting.
- Keyboard and mouse input share a scoped guard. If a turn advances during an action sequence, leftover old-turn inputs are discarded and the new turn is inspected. Reaching the limit records the native boundary before any further input. Overshooting is an explicit technical stop, not an exact-horizon result.
- Canonical periodic empire observations are deduplicated by native tick. Summaries include the native origin, endpoint, elapsed ticks, observed/skipped counts and exact-horizon evidence. New comparisons reject invalid or mixed accounting horizons. Historical recordings are untouched and remain identifiable as legacy screen-date accounting.

## Validation

- 553 regression tests passed, including calendar boundaries, loaded-save offsets, repeated/missed samples, unknown layouts, clock regression, overshoot and input blocking.
- 37/37 saved-screen checks passed.
- An unmodified saved game decoded native turn 200 as 1 AD.
- A disposable diagnostic save modified only copied header time fields, then ran three native turns: 248/960 AD → 249/980 AD → 250/1000 AD → 251/1010 AD. It is excluded from training and strategy comparisons; no live RAM was written.
- Two ordinary matched Science replicas ran through the rebuilt frozen Windows worker. Both began at native turn 2 and ended at 12, exactly ten elapsed turns, at 3760 BC. Both recorded all eleven boundary states, zero missed native ticks, and no keys after the stopping boundary. Each cancelled one stale old-turn input sequence.
- Packaged bot/worker bytecode matches current source. Manifest hashes, ZIP hash, worker startup check and tested executable identities passed.

The save-header turn field is documented in the [CivFanatics SVE research](https://forums.civfanatics.com/threads/sve-file-format.493581/). The runtime field was identified locally against independent snapshots and verified live. Calendar conversion includes Civ's 1 AD era crossing and the 20/10/5/2/1-year step changes; counting itself uses the native counter, not converted years.

## Artifacts

Package version: `20261027T025027Z`. Both the bot and Windows worker were rebuilt. The previous package and worker remain available in the saved pre-change receipt and immutable package folder.

Native evidence: `build/native-turn-clock-probe-latest.json`; matched worker validation: `build/native-turn-clock-comparison-latest.json`; package audit: `build/native-turn-clock-package-audit.json`; candidate receipt: `build/native-turn-clock-candidate.json`.

This validates accounting and stopping behavior, not a strategy improvement. No long batch, remote deployment, telemetry upload or ML training was performed.
