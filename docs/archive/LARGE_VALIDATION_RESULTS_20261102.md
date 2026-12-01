# Large validation results — November 2, 2026

Eight games ran from 8:40 to 10:46 a.m. Eastern, totaling 966 native turns. Seven reached their exact horizon; one ended in a confirmed defeat at elapsed turn 166. No technical ending occurred, all scorecards were valid, and all four paired starting fingerprints matched. The scorecards report zero control errors, which does not establish that every action was correct.

The top-level needs_attention label reflects the early defeat failing the diagnostic's exact-horizon requirement. The batch is no longer running and all eight planned games have results. This is not the earlier incomplete-probe reporting defect.

## Outcomes

| Suite | Replica | Turns | Ending | Cities initially → finally | Population finally | Campaign launches | City-attack orders | Retained conquests |
|---|---|---:|---|---|---:|---:|---:|---:|
| Early 1 | A | 200 | horizon | 1 → 4 | 25 | 0 | 0 | 0 |
| Early 1 | B | 200 | horizon | 1 → 4 | 27 | 0 | 0 | 0 |
| Early 2 | A | 200 | horizon | 1 → 4 | 27 | 0 | 0 | 0 |
| Early 2 | B | 166 | defeat | 1 → 1* | 2* | 0 | 0 | 0 |
| Attack 1 | A | 50 | horizon | 8 → 4 | 21 | 2 | 1 | 0 |
| Attack 1 | B | 50 | horizon | 8 → 3 | 13 | 1 | 0 | 0 |
| Attack 2 | A | 50 | horizon | 8 → 4 | 17 | 1 | 0 | 0 |
| Attack 2 | B | 50 | horizon | 8 → 1 | 3 | 1 | 0 | 0 |

*The defeat summary's last empire observation is not evidence that the civilization survived. Defeat evidence is the archaeology epilogue, recognized twice with full agreement against ARCH.PIC and its previously user-confirmed meaning.

## What we learned

1. The current controller can complete substantially longer evaluations on these positions. All four attack replays reached 50 turns, resolving the previous 15-minute diagnostic truncation. This is reliability evidence for the current build, not a controlled before/after improvement estimate.

2. The initial offensive failure is reproducible. Every attack replay launched at event turn 2 against (50,33). All four recorded Catapult 24 disappearing before or at their first withdrawal. Withdrawals occurred at event turns 6, 5, 5 and 4, respectively, with escort_lost_or_force_outmatched. Only Attack 1 A also listed escort 20 among those first-withdrawal missing members. The combined reason does not mean that every replay lost its escort. Decoded disappearance is not independently confirmed combat loss.

3. More elapsed time alone did not solve offense. Across the attack replays there were five launches and one campaign city-attack order, with zero observed conquests. The single order was at event turn 45 in Attack 1 A: Catapult 2 from (50,28) toward (49,29). Its event explicitly records input sent, not combat confirmed. Every attack replay lost substantial territory by the endpoint, ending with 4, 3, 4 and 1 cities from an eight-city start. These losses are not all attributable to campaign recruitment without further tracing.

4. Early-game target eligibility remains a separate bottleneck. Three early runs never planned a campaign. Their rejection snapshots repeatedly contain unknown_land and often peace_or_not_hostile; some also contain guard/route constraints. These are overlapping snapshot counts across candidates, not independent causal failures. The defeated run planned two campaigns but both withdrew after staging-city loss, without a launch. Expansion to four cities occurred in each of the three horizon survivors, but this did not translate into attacks.

5. Same-policy replay variation is large. Early 2 A survived to 200 with four cities while B lost at 166, despite matching starts and paired seed. Both use the same strategy. The attack endpoints also range from one to four cities on the same saved position. This confirms the need for repeated baseline runs; A/B labels here are replica labels, not different treatments. The automated safeguard comparisons must not be interpreted as evidence that a candidate policy is worse.

## Next useful experiment

Trace Catapult 24 through event turns 2–6 in all four attack recordings: last verified identity, position and movement, nearby enemies, actual input, next observation, and changes in target defense strength. Compare the shared pattern with the prior march diagnosis before choosing one tactical change. Capture missing per-order outcome evidence if needed. Then test a single bounded intervention against the unchanged controller on qualifying positions; retain failures and zero-effect results.

Do not promote larger army quotas or weaker formation/identity guards on these results alone. This was an A/A endurance and mechanism test, not a treatment comparison. Four attack replays share one familiar save; the early runs use two familiar saves. Eight games are not eight independent maps, and the controller has not demonstrated reliable conquest.

Evidence: comparisons/large-validation-20261102T134034Z/session.json, per-suite gameplay-scorecard.json and comparison-report.json, and each job's result.json plus raw episode events.jsonl. No additional games, strategy changes, uploads or deployment were performed for this results review.
