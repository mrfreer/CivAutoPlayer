# Project blind spots: November 1, 2026

This review uses the conversation available in this chat, current local production/campaign code, experiment protocols, raw latest campaign events, scorecards, and previous results. It is not an exhaustive audit of every file or a verification of the live server. No strategy, deployed package, model, or running game was changed.

## New evidence: the army experiment is finished

Source: `build/sustained-army-trial-latest.json` and `comparisons/sustained-army-20261031T174007Z`.

All four games survived the exact 200-turn horizon. Both matched pairs were valid. The offense gate failed.

| Map | Arm | City-turns | Peak observed attackers | Proactive build selections | Campaign launches | Campaign attack orders | Retained conquests |
|---|---|---:|---:|---:|---:|---:|---:|
| 1 | Control | 516 | 5 | 0 | 0 | 0 | 0 |
| 1 | Sustained army | 628 | 5 | 3 | 0 | 0 | 0 |
| 2 | Control | 497 | 4 | 0 | 0 | 0 | 0 |
| 2 | Sustained army | 607 | 6 | 2 | 0 | 0 | 0 |

These are campaign-specific orders, not a claim that no unit ever fought. Peak attackers include different unit types; selections are not completed builds.

Direct inspection of each episode's `events.jsonl` found:

- Map 1 candidate: 196 candidate-rejection snapshots, all containing `unknown_land`, 171 also containing `peace_or_not_hostile`; no campaign plan.
- Map 2 candidate: 196 rejection snapshots, all containing `unknown_land`, 142 containing `peace_or_not_hostile`, and one each containing `home_guard_shortage` and `no_known_land_route`; no campaign plan.
- Map 1 control planned one campaign and withdrew with `assembly_no_progress`.
- Map 2 control never planned a campaign.

These are counts of snapshots containing a reason, not independent failures or mutually exclusive causes. Rejection checks short-circuit: an unexplored target may have further untested blockers.

## 1. We are often improving a downstream step while an earlier prerequisite is absent

More attackers cannot produce a campaign when no target passes screening. The newest candidates did not even reach assembly. `campaign.py` requires a hostile, known, sufficiently weak, reachable target and a guarded base. `bot_profiles.campaign_hostile` preserves peace for Army Aggressive; only explicitly selected Surprise Attack rivals bypass that protection.

This is a mismatch between the conversational meaning of aggressive and the actual policy contract, not necessarily a diplomacy bug. Decide whether the objective is opportunistic attacks during existing hostility or deliberate war preparation. Make discovery, target eligibility, production, assembly, movement, combat and retention separately measurable. Do not silently change treaty policy to make a test pass.

## 2. Our army is an inventory quota, not a coordinated operation

`military_production.plan` counts attackers and surplus defenders across the empire. Campaign recruitment requires proximity within eight tiles, a known route, availability and protected home garrisons. Thus global quota satisfaction need not imply a recruitable force at a particular base. This structural risk is visible in code; it is not established as the cause of the latest candidate failures, which occurred earlier.

Give an operation a target, staging base and unit commitments. Budget troops that can reach that operation, and track actual arrivals. An idle distant troop should not automatically satisfy a local requirement.

Additional mismatches: `recruitment_cost` still scores a two-attacker/one-escort force while the new candidate requires four/two. Eight unchanged assembly turns trigger withdrawal, but the progress signature contains member identity/location/parked state, not production progress. A city can be building the needed reinforcement while the campaign concludes nothing is happening. The one control withdrawal deserves a focused replay before changing that timer.

## 3. The latest experiment changed two opposing things at once

The sustained-army variant both increases proactive production and raises the minimum launch party from one attacker/one escort to four/two. More production could help while a stricter launch threshold delays attacks. A combined result cannot identify which lever helped or hurt.

Test production-only first with launch conditions fixed; then launch requirements separately. A four-arm factorial comparison is another option once target opportunities and run variability are understood. Start with qualifying scenarios, retain zero-effect outcomes, and keep ordinary fresh games as a later generalization check.

## 4. Matched starts are not enough to attribute outcomes to a change

`FOUNDER_COUNTING_RESULTS_20261031.md` records only one candidate/control build-choice difference, at elapsed turn 191. The candidate already had six cities. Fourth-city timings diverged before the changed rule could apply. Its extra cities therefore cannot be credited to that late decision.

Run repeated baseline-versus-baseline games to measure normal variability. Log the first changed decision and first state divergence, and require meaningful exposure to the tested mechanism. Establish a held-out pool of maps/start families; repeatedly inspecting the same two maps turns them into development examples. Report uncertainty and all attempted runs, including technical endings, rather than ranking only successful completions.

## 5. Production lacks an explicit economic model

`production.py` constructs an ordered preference list; the normal context lacks food surplus and shields per turn, and parsed completion times are not used for time-to-benefit comparisons. The new producer is selected by population as a proxy for production. Hard-coded support/guard priorities can consume capacity before expansion or offense gets considered.

Measure net production, food, support cost, completion time, unit travel time, and the opportunity cost of switching. Validate the game's actual economics before optimizing around those features. Audit fixed exclusions such as Barracks as hypotheses, rather than inheriting their comments as evidence. Do not assume a particular building is worthwhile without a test.

## 6. A clean finish can contain strategically wrong actions

The founder experiment had zero recorded technical endings yet three production decisions used an unmatched-city fallback. In `civbot.py`, failure to match the parsed name to state still permits a history-based build choice. This allows the controller to keep moving while losing strategic context.

Separate process survival, correct state identification, action execution, and gameplay success. Track fallback frequency and identify the actual city before making consequential changes where possible. A successful menu selection is not a verified good decision. Hundreds of passing unit tests establish the covered contracts, not full-game competence.

## 7. City-risk prediction answers a different question from defense allocation

The trained model is real ML. The October 27 learned-priority trial also demonstrated real model-driven action changes. However, capture risk under historical play does not estimate the benefit of sending one defender, the cost to its donor, or whether it arrives in time. That pilot had one technical ending and a worse endpoint for the candidate in the complete pair; it did not justify promotion.

Use branching saved situations to compare feasible actions, including retaining the defender. Learn action benefit only after execution and labels are trustworthy. Keep capture versus destruction distinct. Split evaluation by common start/map ancestry as well as game ID when related replays enter the dataset: the current whole-game splitter does not by itself establish independence between replay families. This is a leakage risk to audit, not a proven contamination finding.

## 8. Our measurements need to follow conversions and opportunity costs

City-turns are useful for expansion but not a universal skill score. Survival to turn 200 is not victory; selected Catapults are not completed Catapults; completed attackers are not deployable troops; an attack order is not combat; ownership at the endpoint is not long-term retention.

For offense, measure eligible targets -> plan -> committed production -> verified completion -> recruitment -> rally arrival -> launch -> battle -> capture -> retention, with turns spent and rejection reasons between stages. For expansion, measure candidate sites -> founder commitment -> completion -> departure -> founding -> sustainable city growth. Existing events cover parts of these chains; they need joining, not just more raw logs.

Keep a small outcome panel: technical completion, survival, city-turns, population, research progress, productive capacity, verified losses, and retained conquests. Do not collapse these prematurely into one arbitrary goodness number.

## 9. Version and documentation drift make it easy to evaluate the wrong bot

The sustained-army protocol explicitly says the stable worker package and website bot are unchanged. Watching the website therefore does not evaluate this local experimental binary. Several early ML documents still say there is no model-to-decision connection, while the October 27 trial demonstrates one in an experimental path.

Show build hash, policy variant, profile, model identifier and experiment ID on every run/report/watch view. Maintain one generated status manifest for experimental, validated and deployed behavior. Documentation dates and deployment scope matter as much as feature names.

## 10. Our collaboration has favored adding rules over closing the learning loop

The conversation repeatedly goes from a visible symptom to a plausible fix to a long batch. That is useful exploration, but it can accumulate interacting guardrails without proving the causal diagnosis. More games help only when they expose the disputed decision and record what happened next.

Use a short experiment contract: suspected bottleneck, observable evidence, one change, qualifying situations, expected intermediate action, final outcome, stopping rule, and promotion rule. Allow a diagnosis to conclude that the proposed change is unnecessary. Reserve endurance batches for stability and diverse validation after the mechanism works.

## Recommended next sequence

1. Diagnose target eligibility in a current candidate save: known map, diplomacy and route status. Preserve current treaty behavior while making the blocker explicit.
2. Build a small scenario suite with an eligible hostile city, sufficient home defense and known routes. Require actual assembly, launch and combat before calling an offensive change effective.
3. Compare proactive production with unchanged launch requirements; trace the full conversion chain. Separately test the four/two launch minimum.
4. Repeat baseline runs to estimate noise, then evaluate the winning mechanism across unseen map families and longer fresh games.

The immediate priority is a measurable path from objective to executed action. More weapons, more personalities and more hours are secondary until that path works.
