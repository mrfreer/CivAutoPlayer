# Project status — November 2, 2026

The project is a working Civilization DOS automation and experimentation system. Reliable offensive play remains unfinished. The immediate work is diagnosing why a successfully assembled army fails to reach a city assault.

Follow-up completed: diagnostic completion reporting is repaired and the latest receipts now correctly say needs_attention, with their originals preserved. The march trace identifies progress through formation waits, then missing-member pauses beside an enemy Catapult before withdrawal. See CAMPAIGN_MARCH_REVIEW_20261102.md for evidence and validation. The remainder below records the original review findings.

## Review scope and provenance

Inventoried the active Python tree: 171 root files (including 79 test modules), 89 tools and 14 deployment Python files; 29,826 lines total. All 274 parsed successfully. Indexed the 121 root Markdown documents and examined the main controller, campaign/production integration, recent helpers, launchers, experiment runner and recent results. Cross-checked the latest conclusions against raw result and campaign-event records. This is not a line-by-line audit of every historical source copy, binary, screenshot or archived episode.

This folder is not a Git repository. No Antigravity/Gemini attribution was found in the searched project Python/Markdown files. File dates and frozen experiment copies identify changes, but do not identify their author. Every current root Python file matches its counterpart in the latest campaign-wait-reasons frozen controller. Relative to the preceding escort probe, the differing root Python files are campaign.py, civbot.py and the added test_campaign_reasons.py.

## What exists

- Windows/DOSBox input and capture, OCR and screen recognition, plus direct game-memory decoding and native-turn accounting. The current implementation goes well beyond the README's screen-only description.
- Expansion, production, research, government, diplomacy, exploration, roads/improvements, reinforcement, city protection, campaigns and several personality profiles.
- Unit identity checks, bounded recovery and roster activation verification.
- Bounded batch and paired saved-position experiments, frozen source/build identities, raw events, scorecards, worker packaging, telemetry collector/dashboard, and server deployment/archive tooling.
- Optional local-language-model production choices, frozen production-memory retrieval, and trained city-risk models. There is no demonstrated automatic reinforcement-learning improvement loop.

## Recent work and its actual status

| Work | Evidence and disposition |
|---|---|
| Founder accounting and production explanations | Four 200-turn games completed. Combined city-turns were essentially flat (1,300 vs 1,302), one safeguard failed, and only one production choice actually changed. Experimental. |
| Sustained army production | Four 200-turn games survived, but no coordinated campaign launch, campaign attack order or retained conquest. Increasing army quotas did not solve target eligibility. Experimental. |
| Escort follow-through | Fixed city viewport assumptions and permanent exclusion after failed visits. Both 20-turn replays activated the escort and launched a campaign. Neither recorded a campaign city-attack order. |
| Campaign wait explanations | Added explicit reasons for waits/deferrals, with focused regression and recorded decision-equivalence evidence. Built and replayed locally. Latest replay is incomplete; see below. |
| Menu OCR cache | Promising repeated timing results, but held-out speed gate failed. Remains experimental. |
| Learned defense priority | Model affected real routing decisions. The pilot did not justify promotion; one pair was incomplete and the candidate fared worse in the complete pair. |

Historical evidence includes a Berlin capture and later securing that city. Four subsequent fresh-game attempts did not reproduce the two-city capture objective. These results support a working experimental player, not reliable conquest or proven strong play.

## New finding: latest diagnostic did not finish its planned games

Evidence directory: comparisons/campaign-wait-reasons-probe-20261102T022311Z. Its UTC name corresponds to November 1, 9:23 p.m. Eastern.

The plan requested two serial 20-turn replays. Only start-01-A ran. It hit the 900-second wall limit after 15 native turns (230 to 245), taking 902.36 seconds. Its supervised result is technical_failure/wall_limit. The underlying bot's user_stop label reflects graceful supervisor shutdown, not evidence of a voluntary user cancellation. The second job did not run. The first game ended with seven cities versus eight initially, no observed city gain, and one loss.

The wrapper's session.json and build/campaign-wait-reasons-probe-latest.json misleadingly report phase=finished and games=2. The batch correctly reports needs_attention; comparison-report.json reports complete=false. In tools/run_attack_operation_probe.py:64, wrapper success depends only on subprocess exit code. paired_comparison.py pauses after a technical failure but its CLI can still exit zero. Process completion is being confused with experiment completion.

The useful tactical evidence is:

1. Phalanx 20 and Catapult 24 were activated with verification.
2. The party launched at event turn 2.
3. Three formation_spacing waits occurred at event turns 2–3: proposed moves would place an attacker or escort two tiles from an opposite-role companion, exceeding the rule's one-tile bound.
4. At event turn 5, Catapult 24 and Phalanx 20 disappeared from decoded state and the campaign withdrew with escort_lost_or_force_outmatched.
5. No campaign city-attack order or observed city gain was recorded.

The spacing waits are real planner decisions, but are not proof of deadlock or the cause of the later disappearances. The party moved between waits. Disappearance alone is not verified combat loss. The next investigation should join movement, remaining movement points, nearby enemies and identity evidence across this short interval.

## Source versus normal launch

Start Autoplay.ps1 first selects build/roster-followthrough-candidate.json, which currently points to package 20261028T193407Z. That package exists. The latest diagnostic uses dist-campaign-wait-reasons instead. Therefore normal autoplay does not automatically run the November 1 source changes.

The roster candidate receipt says server_deployed=false. Deployment documents describe a separate server collector/worker, but live server state was not checked in this review. Local experimental binaries must not be assumed to match the website's bot.

README.md was last modified October 16 and contains obsolete descriptions, including no deliberate wars/naval play and offline-only city-risk behavior. Later dated reports are more accurate. civbot.py now contains 4,593 lines and 112 Bot methods, making interaction between policy and controller branches increasingly difficult to review.

## Recommended next work

1. Correct diagnostic status reporting so incomplete/failed jobs cannot appear as a successful two-game experiment.
2. Analyze the recorded event-turn 2–5 march before changing formation rules, troop quotas or defense thresholds.
3. Run a bounded targeted replay with a realistic time budget, explicit completion criteria and verified movement/combat evidence.
4. Keep experiments separate from the normal package until their promotion criteria pass.
5. Establish version control and one current source/build/deployment status manifest, so changes made with different assistants remain attributable and reviewable.

No gameplay source, launcher, package or deployed service was changed during this review. The fresh full regression run executed 740 tests: 717 passed and 23 errored (22 blocked localhost connections and one file-replacement access error). Rerunning all four affected modules with the required access passed. Logs: build/project-review-tests-20261102.log and build/project-review-tests-recheck-20261102.log. No persistent test failure was reproduced; this was not a single unrestricted full-suite run.
