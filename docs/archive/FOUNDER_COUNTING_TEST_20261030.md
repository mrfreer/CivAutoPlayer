# Production explanations and founder-counting trial

The new executable is `dist-founder-counting/Civ Auto Player.exe`. It is an experimental local build, not the stable worker package or the website's running bot.

## Changes

Normal production choices now record `production_reasons_v1`: winning rule, ordered candidates and availability, filtered menu options, support usage/cap, settlement counts and relevant Settler constraints. Forced riot/defense requests and the history fallback receive separate reason labels. The normal log prints a short reason; full evidence is attached to the decision trace. If an external brain is explicitly enabled, the trace retains the rules explanation alongside the model's own source/override trace.

The `actual_founders` comparison variant changes settlement commitment accounting only after four cities. It uses the existing founder candidate count, which excludes sentry/fortified Settlers and IDs assigned to improvement work or road jobs, instead of all living Settlers. Existing queued Settlers still count. Later three-Settler limits use the same selected accounting. Before four cities both arms retain the same early founder rules. Standard launches remain on the original later accounting.

Candidate traces additionally calculate the control choice on the identical observed production context. This measures whether the changed accounting affects a choice; it is not proof of what would have happened in a counterfactual full game.

Both arms share the city-roster retry backoff, decision explanations, current defense/support safeguards and normal controller timing. The menu OCR cache is off. No model training, telemetry uploads, server changes or automatic promotion occur.

## Validation

- Full suite: **714 tests passed** in `build/founder-counting-full-tests.log`.
- All 376 recorded production contexts replayed with unchanged baseline choices. Enabling the candidate changed 11 choices in those same recorded contexts; this is offline mechanism coverage, not evidence of superior gameplay.
- Tests cover trace serialization and lack of context mutation, worker/founder distinction, first-four-city equivalence, queued founders, city targets, free sites, size, support, disorder and defense constraints.
- Frozen/source code equivalence passed for the controller, production, expansion/trial policy, unit registry/selection, roster policy, quick selection, input and diplomacy guards: `build/founder-counting-audit.json`.
- A legacy 23-frame manifest returned 22/23 under both the candidate and the existing verified worker, with identical classifications. Its worker-identity image expects `map` but both versions classify it `popup`; this pre-existing expectation discrepancy is retained in `build/founder-counting-screen-audit.json` and `build/founder-counting-baseline-screen-audit.json`. The full regression suite above passed. No new recognition regression was observed in that comparison.

## Unattended test

Four games on two familiar archived ordinary one-city starts, 200 elapsed native turns each; Surprise Attack profile in both arms. Map 1 runs A/B, map 2 B/A, with matched bot seeds 23011 and 23012. These are exploratory maps, not independent holdouts. Source controllers and evaluator are copied into the run directory; build, game assets, glyphs and loaded states are checked within pairs.

Primary metric: city-turns through native elapsed turn 200. Safeguards: no lower survival and no greater than 10% population or technology-count regression at observed turns 100 and 200. Missing observations and technical endings censor pairs; no interpolation or automatic retries. Both pairs must improve and pass safeguards for the pilot to pass. Report whether the candidate reached four cities and how often accounting actually changed a choice.

The runner uses two concurrent games with at least 3 GiB initial commit reserve, one with 2–3 GiB, and refuses to launch below 2 GiB. It stops owned games if the reserve is exhausted. Each game has a 90-minute cap and five-minute native-progress watchdog. One-worker maximum is about six hours plus startup/cleanup; two-worker maximum is about three.

At setup, reserve fell below 2 GiB. The first queued launch briefly saw 2.05 GiB, but the child recheck found insufficient memory and exited before any game or trial was registered. This is retained as a prelaunch resource failure, not a game outcome. A hidden local queue is registered in `build/founder-counting-queue.json`. It now waits up to six hours for **2.5 GiB** to leave startup headroom above the trial's own 2 GiB floor, then launches the validated trial automatically. If inputs change while waiting, it stops for revalidation. Windows is kept awake by the queue and test runner while active; lid/lock/sign-out/restart behavior can still interrupt capture or the processes. Keep the desktop plugged in, signed in, and unlocked. No attendance is required after startup.

Queue logs: `build/founder-counting-queue.log` and `build/founder-counting-queue-error.log`. Once launched, `build/founder-counting-trial-latest.json` points to the results directory. The runner saves raw episodes, per-map `gameplay-scorecard.json`, session state and a final `REPORT.md` automatically. Queue expiry does not count as a played game.

To cancel before or during launch, create `build/founder-counting-queue.STOP`. After launch the experiment root's `STOP` also cancels its owned workers. Completed and interrupted records are retained locally.
