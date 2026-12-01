# Founder-counting trial: completed results

All four games completed exactly 200 native turns. Both pairs had verified matching initial states and valid scorecards. No control errors or technical endings were recorded. The single-worker run lasted about three hours, ending October 30 at 10:19 p.m. Eastern (October 31 02:19 UTC). The overall pilot gate failed; no strategy was promoted.

| Map | Control city-turns | Founder-counting city-turns | Difference | Final cities A → B | Safeguards |
|---|---:|---:|---:|---|---|
| 1 | 601 | 688 | +87 (+14.5%) | 4 → 6 | Passed |
| 2 | 699 | 614 | -85 (-12.2%) | 5 → 4 | Failed |

Across both starts, the totals were 1,300 versus 1,302 city-turns, essentially flat. This descriptive total is not a statistical estimate. Final city counts include any acquisitions as well as founding; they must not be labeled as counts of founded cities.

At turn 200, map 1's candidate had population 32 versus 26, and 20 technologies versus 21. Map 2's candidate had population 27 versus 30 and 21 technologies in both. The specific safeguard failure on map 2 was at turn 100: population 14 versus 16, a 12.5% decline exceeding the predeclared 10% limit. All runs survived the horizon; this is not a confirmed victory.

## Most important finding: very little exposure to the changed decision

Candidate production traces recorded 21 decisions after reaching at least four cities (12 on map 1 and nine on map 2). Only **one choice differed** when the control rule was evaluated against the identical observed context.

In New York on map 1, event turn 192 (elapsed native turn 191), the candidate selected **Settlers** where the control selector would choose **Library**. The empire already had six cities and a target of seven, one living Settler assigned outside the founder candidate count, zero actual founders, no queued Settlers, one available site, and support usage two out of four. Counting the worker as a promised city consumed the available site in control; excluding it allowed the candidate to request a founder. This confirms that the intended accounting change operates. It does not prove the new Settler completed or founded a city before the endpoint.

The candidate already had six cities before this sole changed build choice. Its higher final city count therefore cannot be attributed to this late decision. Moreover, fourth-city timing already differed before the rule could apply: elapsed 102 versus 75 on map 1, and 62 versus 83 on map 2. Later game trajectories were not deterministic despite matched starts. Timing/RNG and other uncontrolled trajectory variation obscure the policy effect in these ordinary full-game comparisons.

## Diagnostics now available

Winning-rule logging successfully identified normal and forced decisions. Three decisions used the history fallback because a city could not be matched to the available state; these remain a useful identification issue to investigate. The new explanations make these distinct from intentional strategy choices.

City-roster diagnostics recorded 97 refresh requests and 61 confirmed refresh events across the four games. A request is not a successful visit. There was no concurrent comparison of old versus new inspection scheduling, so these counts do not establish a speed or reliability benefit from the shared retry-backoff fix. Zero control errors is also not proof that every action was correct.

## Conclusion and next experiment

Keep actual-founder counting experimental. The test validates unattended execution, complete native-turn scorecards, decision explanations and one real mechanism activation; it does not establish a gameplay improvement or inferiority caused by the rule.

The next useful test is a targeted saved-position comparison that starts with at least four cities, identifiable road/improvement workers, available sites, spare support, and a city ready to choose production. Verify that A and B actually choose different builds immediately, then follow founder completion, verified founding, city-turns, survival, population and technology. Repeat across several qualifying positions. Predeclare the opportunity criteria and retain zero-effect positions; do not choose starts by observing favorable final results.

No new live experiment was launched during this results review. All records remain local; no model training, telemetry uploads, server changes or production promotion occurred.

## Evidence

- `comparisons/founder-counting-20261030T232026Z/protocol.json`
- Same directory: `session.json`, `REPORT.md`, and per-map `gameplay-scorecard.json`.
- Raw decision traces: per-map `jobs/*/attempt/episodes/*/events.jsonl`.
- Test/build description: `FOUNDER_COUNTING_TEST_20261030.md`.
