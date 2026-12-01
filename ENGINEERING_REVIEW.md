# Reliability engineering review — November 30, 2026

Objective: 100 consecutive native Civilization turns without human intervention. No gameplay features or major architectural changes were added. This review separates static findings, offline tests, historical observations, and live acceptance.

## 1. Five biggest architectural bottlenecks

Ranked by reliability impact and current evidence, not measured execution time:

| Priority | Bottleneck | Evidence and consequence | Smallest useful next step |
|---|---|---|---|
| 1 | Inconsistent action completion contracts | `act`, `select_item`, `select_row`, `game_menu` and handlers mix “input delivered”, “screen changed”, “handler consumed screen”, and “intended state achieved”. `select_item` ignores its final wait result. A later failure can be attributed to the wrong decision. | Add postconditions to the first failing action family demonstrated by the fixed benchmark; preserve separate attempted/verified/unverified outcomes. |
| 2 | Recovery can repeatedly hide the first failure | `_run` catches ordinary exceptions and continues every second. Latest historical run logged 122 control errors, beginning with Empty DOSBox client, before watchdog/fatal termination at turn zero. Independent screen, selection, movement, and watchdog guards have different deadlines/reset rules. | Reproduce client-capture failure; add a bounded retry budget for this specific error before designing a global recovery framework. |
| 3 | State and identity are assembled from asynchronous sources | `snap` caches memory up to one second; frame bursts, selected unit, map decoding, hidden-unit cache, and one-based legacy turn access coexist. Memory and image reads are not an atomic observation. Some failures and turn changes are safe handoffs, not successful actions. | Log observation age/identity at the failing boundary; test delayed/missing reads and turn changes. Only introduce an observation envelope if benchmark failures justify it. |
| 4 | Controller and strategy share mutable, optimistic bookkeeping | The roughly 4,900-line `civbot.py` combines recognition, menu navigation, military/worker policy, retries, and pending flags. Options, research and revolution flags advance before confirmation; site targets can be removed before founding. | Move bookkeeping commits behind verified results in individual failing paths; keep existing pure planners. Do not rewrite the controller into a new framework first. |
| 5 | Validation does not enforce a single reproducible acceptance contract | Existing saved-game runner rejected the active Standard profile; desktop tests use fresh worlds, different difficulties, and long horizons. Source snapshots and many frozen binaries coexist. Full regression discovery is currently not green. | Freeze saves, configuration, executable, OCR and seeds, use exact native-turn scoring and retain failures. Resolve test blockers before a new executable/live acceptance. |

## 2. Action-success assumption audit

`ACTION_VERIFICATION_INVENTORY.md` indexes **205** input/verification call sites across current top-level Python and `tools/`. Regenerate with `python tools/audit_action_verification.py`. Frozen build/distribution/history copies and tests are excluded. The JSON companion is `build/reliability-action-inventory.json`. This is a syntactic coverage index, not proof that every dynamic call or semantic assumption is detected. The following is the semantic audit of active gameplay paths; a handler returning True sometimes means “handled”, so that alone is not classified as a false success.

| Path | Missing or weaker-than-required verification / optimistic bookkeeping |
|---|---|
| `select_row` | If no highlight is found, assumes it is already on the target. Arrow delivery and final highlight are not checked; final wait is ignored. Used for options, revolution confirmation and rates. |
| `select_item` | Checks target highlight, then sends Enter, ignores wait result and returns True. Production/government callers add semantic checks; research and some fallback callers do not. |
| `click_and_wait`, `game_menu` | Click and generic screen change do not prove the requested dialog opened; wait result is discarded and `game_menu` returns True. |
| `configure_options`, `empire_actions` | `options_done=True` precedes configuration. Unreadable/no remaining OCR rows can terminate toggling without proving each requested checkbox state; exit is unverified. |
| `empire_actions` revolution | `revolution_done` and attempt turn set before menu opening; failed attempt may suppress retries for 12 turns. Confirmation clears `want_revolution` before verifying selection. Later government adoption is verified separately. |
| `empire_actions` economic/defense scheduling | `funds_low`, `disorder_seen`, quiet-period timestamps and `defense_due` are consumed before the associated work is known to succeed. Rate changes do have later memory checks, but these use cached `snap()` and do not carry an explicit transaction identity. |
| `handle_menus` research | `researching=pick` precedes `select_item`, whose return is ignored. No fresh current-research field/postcondition verifies acceptance. Monarchy-known inference from disappearance in choices can compound this. |
| `act` movement | Good position/movement polling exists, but returns True for a popup, changed panel, changed selection, missing unit, or any movement tuple change. These are handoffs/possible combat outcomes, not proof of reaching the intended adjacent tile. Stack disambiguation uses any candidate state change, including disappearance. |
| `act` non-direction orders | Fortify, sentry, wait, skip and build without a tracked movement state fall back to generic screen change. No uniform verification of the requested order flags exists. |
| `site_plan`, `handle_city_name` | Non-capital site target is popped before sending build. Name text is checked, but acceptance/owned city creation is not linked to that order. Capital founding has a dedicated later location check; subsequent cities do not share it. |
| `handle_unit` worker orders | Busy state is positive evidence of an accepted job, but when that evidence is absent a generic screen change still ends the attempt. A missing result can mark the job bad; no uniform terrain-completion correlation. |
| `handle_unit` selection advance/fallback | Exhausted/unknown units send Space and return; bounded later reacquisition exists, but the individual selection advance is not confirmed. Treaty fallback consumes `treaty_block` before `act`, ignoring its result. |
| `selection_retry`, `separate_unidentified_stack` | Wait/separation are recovery probes. Returning to acquisition or changed/missing candidate state should not be counted as a completed gameplay action. |
| `recover_unit` | Better polling exists, but any busy/fortified/sentry flag or movement/year change verifies recovery, not necessarily the specific fortify/sentry/skip request. Cleared plans are not rolled back on failure. |
| `handle_popup` treaty cancellation | Assumes the highlighted first answer is Cancel; no highlight check. Sets blocked-route and treaty flags without confirming cancellation. Generic popup Enter/Space fallbacks also do not establish semantic outcomes. |
| `handle_danger` | Escape wait is ignored; handler consumption does not establish that the dangerous dialog closed. Shared Enter guard does not bound all Escape retries. |
| `handle_diplomacy` | Highlight is verified, but exit/progress polling can time out and still return handled. Answers are appended before confirmation. `finish_diplomacy` logs overall memory differences, not a per-answer postcondition. |
| `handle_continue` | Several acknowledgements send Space/Enter and ignore wait result. Guards bound repeats, but there is no individual semantic completion result. |
| `handle_fullscreen` | `want_change` is cleared before clicking Change; no verified production-menu arrival. Roster and general city exits use Escape without proving map return. |
| `choose_production` exits | Production commitment has actual decoded verification. Early/final Escape paths discard departure wait results; these must not be confused with verified project commitment. |
| `maybe_manage_city` | City click consumes per-city scheduling and returns handled after generic wait; no target-city identity check like `open_city`. |
| `open_city` | Strong typed-name, dialog-departure and final city-name checks exist. Intermediate `want_change=True` is optimistic and can survive an exception; default centered-tile fallback is weaker but final identity is checked. |
| `wake_campaign_attacker`, `handle_security_visit`, `handle_exploration_visit` | Activation has order-flag checks. Immediate observations may be too early, attempt/visit records are consumed before success, and city-screen Escape exits are not verified. Do not label these completely unchecked. |
| `buy_security_defender` | Main purchase checks selected project, quote, treasury debit and increased shields. The unaffordable fallback's `select_item(best)` is unchecked, and final Escape is unverified. Funding is explicitly not deployed-unit confirmation. |
| `step` end turn | Enter wait result ignored; native clock later verifies progression. This is delayed verification, not evidence that an Enter completed a turn. |
| `start_new_game`, `start_saved_game`, `wait_for_map` | Startup includes fixed key/sleep sequences and assumed intermediate menus. Saved-slot/menu recognition and later comparison memory fingerprint mitigate this; ordinary fresh startup does not verify each intermediate selection. |
| Direct `winio` calls and diagnostic tools | Clicks, typing, quiz learning and utilities bypass `Bot.press` input events; low-level SendInput/PostMessage delivery cannot establish game acceptance. All discovered sites are listed in the inventory. Do not run one-off diagnostic scripts as benchmark agents. |

Existing strong checks worth preserving: production byte decoder and committed-menu recovery, government memory confirmation, quiz answer highlight plus explicit game verdict, capital location confirmation, city visit identity, unit selection lease/guard, rejected route memory, and native-clock input boundaries. They are a foundation to extend, not grounds for replacing everything.

## 3. Reproducible fixed-save benchmark

Prepared artifact: `benchmarks/reliability-100-v1/plan.json` and its four `starts/` SVE/MAP pairs. First four entries from the existing pre-founding receipt were selected without reference to performance. Both files were SHA256 checked before copying; duplicate pairs are rejected by the existing runner. Receipt records native turn 1 and zero cities; the existing protocol permits this because Save is absent at turn zero. These are real local saves, not synthetic fixtures.

Eight sequential jobs: two identical Standard replicas per save, matched seed per pair, aggressive tribal village exploration and early city roads in both replicas, 100 elapsed native turns from load. A/A tests repeatability; DOSBox/UI timing may still differ. No live benchmark was launched in this review. The full-suite gate is currently failing, so no claim of 100-turn acceptance is made.

Prepare new independent directories (existing directories are refused):

```powershell
python reliability_benchmark.py prepare --output benchmarks/reliability-pilot-v1 --turns 10
python reliability_benchmark.py prepare --output benchmarks/reliability-100-v2 --turns 100
```

The pilot plan contains all four pairs; begin with the first pair and review it before full execution. Use the existing runner, passing a freshly tested/frozen binary and known game assets. Example parameterized command (paths must refer to the actual tested artifacts):

```powershell
python paired_comparison.py run --output benchmarks/reliability-100-v1 --bot $BotExe --dosbox $DosboxExe --base-config $ConfigFile --game-dir $GameAssets --glyph-template $GlyphFile --max-seconds 7200 --stall-seconds 180
python reliability_benchmark.py score $EpisodeDirectory --horizon 100
```

Freeze wall-time limits before launch; use the pilot to revise 7200 seconds if needed, recording the revision before the full runs. Keep one backend/window mode and one worker. Runner records hashes for binary, DOSBox, config, OCR and game assets; each job gets isolated save copies and OCR state. The plan freezes all currently consumed gameplay CIV_* flags to their source defaults (off) and OPENBLAS_NUM_THREADS=1; both replicas use the same values. This is an explicit conservative source baseline, not an assertion that old launchers used these flags. The runner includes these values in execution identity and overrides ambient values. Background mode, if explicitly selected, is recorded separately and overrides the foreground default. Preserve `execution.json`, plan, context, event JSONL, screenshots, supervisor output and summary. STOP file stops the batch; partial jobs are retained rather than silently rerun. Rebuild after adding the new `reliability.py` dependency; old executables do not contain this logging.

Acceptance per episode: exact requested elapsed native horizon; verified comparison start; clock events and periodic observations covering every tick 0..H; zero skipped native turns, focus pauses and control-error events; final observation at the boundary. Batch pass requires all eight jobs, no reruns excluded, and no external/manual intervention (the controlled operator protocol must establish that; logs cannot prove absence of unrecorded manual input). Defeat is a gameplay outcome but fails the 100-turn target. Technical stops, missing evidence and unfinished runs fail acceptance. Never convert missing observations to zero economic performance.

## 4. Structured failure logging added

`EpisodeRecorder` now runs a bounded, in-memory `reliability.Trace` reducer over its existing append-only JSONL stream. Each event gets native-turn context, preceding input-intent sequence, and earliest anomaly in that native turn. Summary retains the earliest anomaly in the run and counts. `Bot.press` logs intent before delivery; `wait_change` logs its Boolean outcome and calling function/source line, explicitly labeled UI-change-only. No additional capture, memory polling, input, or gameplay decision was added.

Anomalies include decode/missing observation errors, control errors, wait timeouts, rejected movement edges, negative verification and unresolved production results. Recovered anomalies remain in the log. A route rejection may be normal; anomaly count is not failed-action count. The preceding input is a temporal pointer, not an assertion that it caused a later error. Across-turn action transactions, direct click/typing coverage and specific postconditions remain gaps; no logger can infer an unobserved root cause. Current events preserve the earliest **observed** divergence instead of overwriting it with the final watchdog symptom.

Historical read-only evidence is in `build/reliability-historical.json`: latest five reports reached 50 (quiz unverified), 346 (defeat), 49 (quiz unverified), 44 (watchdog/user-stop), and 0 (watchdog/fatal error) turns. Different starts/difficulties/revisions mean these are not paired benchmark results. The last run's first control error was sequence 30, `RuntimeError('Empty DOSBox client')`; the summary counted 122 control errors. That supports prioritizing capture/recovery diagnosis, not assuming a strategy weakness. The 346-turn run shows long autonomous progression is possible; it does not validate the current fixed benchmark.

## 5. Testing strategy without DOSBox

Use existing pure functions and replay assets before adding abstractions:

| Decision boundary | Existing offline seam | Useful independent assertion |
|---|---|---|
| Production | `production.choose_by_rules(options, context)`, `tools/replay_decision_corpus.py` | Legal offered choice; protect invested build; no settler at disallowed population/support; deterministic replay of frozen context. |
| Research/government | `strategy.pick_tech`, `pick_government` | Offered choice, prerequisite routing, desired government. Test decision separately from menu acceptance. |
| Expansion | `sites`, `expansion_policy`, `terrain`, `navigation` | Wrapped spacing, reachable sites, no reserved-site conflict, target survives failed founding. |
| Economy | `research_budget`, `construction_budget`, `city_productivity`, `project_safety` | Rates within bounds, treasury pressure, reset windows on stockpile/identity changes. Stockpile deltas are not gross yields. |
| Military/exploration | `campaign`, `donor_safety`, `city_security`, `exploration`, `exploration_director`, `naval_exploration` | Do not strip required garrisons; unreachable destinations rejected; assignment remains coherent after loss or identity change. |
| Controller contracts | `screen_replay`, recorded frames, mocked `snap`/input/time | Dropped/duplicate keys, unchanged highlight, popup interruption, native-turn boundary, delayed reads and missing unit do not become semantic success. |

Persist decision input + legal options + selected result + explanation + source hash. Split fixtures by originating save/run, not adjacent turns, to avoid leakage. Replay is regression evidence, not proof of strategic superiority. Only add new simulation interfaces when existing functions cannot expose the benchmark failure. Existing production replay and hundreds of rule/controller tests already offer substantial coverage.

## 6. Quantitative metrics and interpretation

| Metric | Definition / availability |
|---|---|
| Autonomous turns | Native final counter minus verified start counter; report longest uninterrupted interval, missing ticks, focus pauses, errors and stop reason. Exact no-gap 100 is the acceptance gate. |
| Success rate | Accepted runs / all eight scheduled runs, showing each save and replica. Unrun/failed jobs remain visible. Eight successes are screening evidence, not a population-level reliability guarantee. |
| Failed actions | Semantic mismatch or deadline-expired action / all attempted semantic actions, separately by family. **Currently unavailable globally**; production result statuses support a narrower denominator. Never use input count as action count. |
| Unverified actions | Unverified/interrupted results and missing-result attempts, separately from confirmed failures. Add coverage percentage when all attempted action families have IDs. |
| Repeated actions | Current report exposes adjacent same key/modifiers/purpose in one native turn as a proxy. Menu arrows legitimately repeat. Desired metric is same intent + same entity + unchanged precondition fingerprint; only implement once failing traces justify it. |
| Economy | Gold, population, tech count, disorder cities at observed ticks 0/10/50/100; gold/population/tech deltas and per-native-turn deltas. Food/shield stockpile trends from existing productivity diagnostics; do not label these income or net yield. |
| Expansion | Owned cities at checkpoints and net change. Existing recorder counts observed city gains/losses; these mix founding, capture and destruction. Distinguish verified founded/captured/lost identities before claiming founding rate. Existing `gameplay_scorecard` measures city-turns without filling gaps. |
| Efficiency | Wall seconds / elapsed native turns, capture/selection timing via existing profiler; compare matched runs. Reliability precedes speed. |
| Failure provenance | Earliest observed anomaly sequence, input intent pointer, source function/line, terminal reason, and recovery attempts. Recovered anomalies are not automatically terminal causes. |

`reliability_benchmark.py score` implements conservative acceptance, native progress, checkpoint economy/expansion, repetition proxy and anomaly reporting. Unsupported global failure rate is explicitly null rather than a misleading zero.

## 7. Prioritized improvement plan and gates

1. **Make the validation baseline usable.** Resolve retired-profile expectations, launcher-flag disagreement, production-overlay regression, and local-socket test execution restrictions. Freeze source/assets/environment and run the 10-turn first pair. No strategy changes.
2. **Reproduce the earliest technical failure.** For Empty DOSBox client, replay zero-sized/minimized/unready capture and test bounded recovery/stop. The trace must identify capture failure before watchdog. Measure frequency in fixed saves before changing capture backends.
3. **Fix the highest-frequency unverified action family.** Likely candidates are generic row selection, research/options flags and non-capital founding; ranking is provisional until measured. One explicit postcondition and bounded retry per family, with failure-injection replay. Re-run the same saved position and first pair.
4. **Complete eight 100-turn A/A runs.** Keep all failed attempts; report every map, horizon and first divergence. Promote only with eight accepted runs and no unexplained verification gaps for the repaired action family. Check economy/expansion for regressions but do not optimize them yet.
5. **Consider small architectural extraction only if measured failures persist.** A shared action-result type or consistent observation envelope may then be justified. Require fewer semantic failures/repeats and no throughput regression beyond a predeclared tolerance on matched saves. Defer broad state-machine rewrites, new planners, learning systems and gameplay features.

## Validation performed

Focused suite: 71 tests passed (`build/reliability-focused-tests.log`), covering new provenance/acceptance behavior plus experiment recording, saved comparisons, native turn accounting, controller timing and menus. Frozen saves were checked and copied; inventory and historical report were generated without game input.

Full discovery: 876 tests ran in 83.364 seconds; 3 failures and 23 errors (`build/reliability-full-tests.log`). 22 errors concern socket permissions in local HTTP tests; one is a retired BERZERKER catalog lookup. Two failed subcases concern CIV_ESCORT_COORDINATION launcher expectations, and one concerns a committed production overlay's expected Escape. The full suite is not passing. No tested executable or live acceptance is claimed. These checks do not justify major architectural changes.
