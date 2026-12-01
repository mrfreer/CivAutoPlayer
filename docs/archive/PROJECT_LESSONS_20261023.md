# What we have learned — October 23, 2026

The project now supports recorded games, bot personalities, reproducible saved-start comparisons, offline model training, and investigation of individual failures. Those capabilities make improvement measurable. They do not establish that the current bots reliably win or improve automatically by playing.

## What the bots have demonstrated

- **Real offense is possible.** The October 21–22 batch contains two verified Egyptian city captures in one ordinary Science-bot run. Both cities were subsequently lost; capturing and retaining territory are separate milestones.
- **Sustained development is possible.** The audited Balanced run held seven cities for 97 observed turns. It later fell to four cities and stopped technically. Seven is the maximum for that overnight batch, not an established all-time project record.
- **Long games and an endgame are possible.** That batch had 56 attempts reaching 400 completed turns. A 608-turn run reached the Hall of Fame, but no victory was verified. Reaching an ending, surviving a time limit, and winning must remain separate labels.
- **Attackers can leave home promptly.** Observed Catapult departure delays dropped markedly in later policies. Different maps, versions and run lengths mean these operational observations are not a controlled estimate of strategic superiority. Assaults remain much rarer than deployments.

Source: [overnight report](OVERNIGHT_REPORT_20261022.md), [seven-city review](SEVEN_CITY_RUN_REVIEW_20261022.md).

## What appears to matter strategically

**Safe expansion is promising, but city count alone is insufficient.** Longer-running cohorts more often had a second city early and less early enemy pressure. These are associations: geography and selection of surviving runs can contribute. An empire also needs to retain its cities, sustain production, replace losses and research useful technology.

**Survival can conceal stagnation.** The seven-city case spent its final 121 observed turns at zero science, gained no further technologies, had no Catapult sightings, and recorded no connected city pairs. Those are concrete weaknesses to investigate, not proof that any single fix would have prevented its collapse.

**Movement is not military success.** Measure attackers built, departure, arrival, actual assaults, ownership changes, reinforcement and retention separately. A sent attack command does not establish a capture. A temporarily absent unit does not establish its death.

**There is no established best personality.** Army Aggressive, Builder, Balanced and Science need repeated matched-start comparisons. One Science run capturing cities does not prove Science is the strongest attacker.

Sources: [long-run findings](LONG_RUN_FINDINGS_20261019.md), [seven-city review](SEVEN_CITY_RUN_REVIEW_20261022.md).

## The completed research-budget experiment

Three matched pairs produced six completed 60-turn runs: 360 analyzed turns. Each pair used matching loaded states and one executable. The first pair used an earlier build; the remaining pairs used the corrected confirmation guard. They are reported separately.

Only the third completed treatment game exercised the recovery rule. Four verified changes restored science to 20% twice. Compared with its control:

| Measure | Control | Recovery treatment |
|---|---:|---:|
| Zero-science turns | 50 | 36 |
| New technologies | 0 | 0 |
| Cities at the common observed horizon | 3 | 3 |
| Gold at that horizon | 80 | 5 |
| Disorder city-turns | 96 | 101 |

The mechanism works, but this single pair does not establish a stronger civilization. Keep the policy experimental. The other two pairs did not trigger recovery, so their differences cannot demonstrate its effect. Calendar alignment, execution variability and one documented technical retry further limit causal conclusions.

Source: [complete budget results](RESEARCH_BUDGET_EXPERIMENT_RESULTS_20261022.md).

## Reliability remains a major bottleneck

In the October 21–22 batch, 175 of 195 visually reviewed technical stops involved unit identification. That is about 90% of technical stops, not 90% of all games. A readable unit label and an array of unit records do not by themselves identify which live unit is selected. Screen timing, stacked units, movement values, hidden-unit decoding and viewport alignment all matter.

The repeated-Enter investigation found an ordinary ocean band being mistaken for a popup. A second false stop arose because a Find City dialog left end-turn text visible behind it. Both cases now have regression coverage. The corrected build passed 420 tests and 16 frozen screen checks; both replicas of the previously interrupted start subsequently completed 60 turns. A separate identity failure still occurred during the continuation, so these checks are not proof of general reliability.

Bound retries, save the screen and state, record the caller, and require evidence of progress. Repeating an input hundreds of times is neither recovery nor learning. Avoid replacing every unidentified-unit stop with an irreversible disband command.

Sources: [Enter guard](ENTER_RETRY_GUARD_20261022.md), [unit-selection investigation](UNIT_SELECTION_DIAGNOSIS_20261022.md).

Later October 23 work added a guarded memory-selector resolver. Two agreeing
slot fields and a civilization field matched 41 reference samples across
12 units in two civilizations. A six-turn live validation matched the actual
mover in 15 eligible movement checks, including two from stacked tiles.
The captured `0.2` versus two-thirds movement mismatch also has a regression
repair. These are bounded validation results; a lower overnight failure rate
has not yet been demonstrated. See [memory-assisted identification](MEMORY_UNIT_IDENTIFICATION_20261023.md).

## Machine learning exists, but is not an autonomous learning player

The city-danger v2 logistic-regression model was trained offline. Its dataset contains 255,256 city-turn windows from 911 eligible recordings; overlapping windows are not independent games or capture events. On the reported fresh held-out comparison, v2 warned about 24 of 34 captures with fewer false-alert windows than v1. A simple proximity rule warned about 33 of 34, so v2 failed its promotion gate and remains disconnected from gameplay.

It predicts city-capture risk; it does not learn all of Civilization, choose all actions, or retrain itself during every game. The large batch discussed here used rules. More recordings can support training and evaluation only after quality checks, labeling, separate holdouts and explicit training. Diagnostic observations can include hidden information, so they do not establish normal fog-of-war play.

Source: [v2 model evaluation](models/city-danger-v2-20261018/UPDATE_REPORT.md).

## How to make the next tests more useful

1. Fix common identification failures using saved evidence and bounded reproductions.
2. Test budget and happiness together from underfunded checkpoints that actually trigger the proposed behavior. Verify the action before judging its consequences.
3. Test capture-to-garrison and reinforcement behavior, measuring retention after a capture.
4. Use repeated control-versus-control runs to measure execution variability, then repeated matched A/B pairs changing one policy at a time.
5. Reserve large overnight batches for changes that have passed focused checks. Track technical reliability separately from gameplay quality, and retain failures and unfavorable outcomes.

Road connectivity, expansion and personality comparisons remain useful test targets; the reviewed seven-city run and recent budget pilot do not establish a general winner for those policies. The completed desktop comparison has stopped. No new games or remote changes were made for this summary.
