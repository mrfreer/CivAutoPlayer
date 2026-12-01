# What distinguishes long Civilization runs?

Local descriptive review, 2026-10-19. Source: 1,254 unique summarized episodes under batches/, with periodic events.jsonl observations. No remote records were fetched. Counts reflect this snapshot while other games may still be running.

## The outcome distinction

363 runs reached at least 300 completed turns; 180 reached at least 400. Of the 363, 275 eventually had a confirmed defeat, 49 a technical failure, 20 an interruption, 13 survived their configured horizon, and 6 have unknown outcomes. No confirmed victories appear in the local inventory. Survival is useful evidence, but is not victory.

Among 336 runs ending at 0–50 turns, 262 were technical failures, 54 reached a configured horizon, 16 were interrupted, 3 had confirmed defeats, and 1 was unknown. A 40-turn stop generally cannot be treated as poor strategy.

## Comparable early checkpoints

Measurements use the first periodic observation at turn T through T+2, only for runs completing at least T turns. Defense means summed unit defense at city coordinates divided by city count; hidden-unit caching and decoder coverage limit precision. City distance is wrapped geometric tile distance, not travel distance, terrain safety, or opponent aggressiveness.

| Measurement | Reached 300+ turns (363) | Defeated at 151–299 turns (199) | Defeated by 150 turns (24 total) |
|---|---:|---:|---:|
| Mean nearest enemy-city distance around turn 40 | 11.1 | 9.4 | 8.3 (22 observed) |
| Hostile unit within six tiles of a city around turn 40 | 18% | 24% | 45% (22 observed) |
| Any observed nearby hostile in turns 1–40 | 103/358 (29%) | 86/198 (43%) | 15/23 (65%) |
| At least two cities around turn 100 | 132/363 (36%) | 32/199 (16%) | 0/14 |
| Mean total population around turn 100 | 6.1 | 5.3 | 4.6 (14 observed) |
| Mean known technologies around turn 100 | 8.3 | 8.1 | 9.1 (14 observed) |
| Mean garrison defense per city around turn 100 | 3.0 | 3.1 | 1.9 (14 observed) |

The small early-defeat group and its shrinking checkpoint sample need particular caution. These figures describe selected cohorts, not population survival probabilities; short technical failures have unknown counterfactual gameplay outcomes.

## What the evidence supports

**Early breathing room matters.** Longer games had fewer early nearby hostiles and more distance from enemy cities. In all seven code-version groups with at least five long runs and five 151–299-turn defeats, the long group also had a larger mean enemy-city distance at turn 40. This recurring direction is descriptive, not a significance test. Geography is a plausible contributor; the logs do not establish enemy personality, navigable routes, or whether a distant rival was aggressive.

**Using that room to grow is promising.** By turn 100, a second city was much more common in the long group, alongside greater total population. This may reflect better land and fewer attacks as well as successful bot decisions. It does not prove that forcing earlier settlement will improve survival: expansion can expose a weak city or consume defense resources.

**The bots are not isolated forever.** Around turn 300, 64% of the long group had a decoded hostile unit within six tiles of a city; around turn 400, 76% of the 180 eligible runs did. The median garrison defense per city grew from 2 at turn 40 to 5 at turn 300. Almost all city positions had a recorded defender. However, shorter midgame defeats had similar early garrison strength, so garrisons alone do not distinguish success.

**More research alone did not distinguish longer survival.** Known-tech counts around turn 100 were similar for long runs and midgame defeats, and higher in the small early-defeat sample. This does not disprove a Science strategy; it argues against assuming research speed alone solves survival.

**Order was usually maintained, but is not a unique advantage.** Only 5/363 long runs had any city in disorder around turn 100, compared with 4/199 midgame defeats. Long games generally grew without early disorder, but so did many eventual shorter defeats.

**Length can hide stagnation.** At turn 300, 155/363 long runs still had at most one city. Track population, cities, research progress, expansion, city losses and offensive outcomes alongside survival duration.

## Examples worth replaying

- 20261017T221633_2fe9ff0d: 581 turns, ended technically. At turn 100: two cities, population seven, eight technologies. At turn 300: eight cities, population 36, 25 technologies. At turn 400: eleven cities, population 54, 31 technologies, no disorder. Nearest enemy city was only one tile away at turns 300/400 and nearby hostiles were present. This is evidence of substantial development under proximity pressure, not perpetual isolation; ownership changes must be checked before calling that expansion conquest.
- 20261019T015031_17b03d41: 601 turns, ended technically. At turn 300: two cities, population 20, 13 technologies. At turn 400: still two cities and population 20, with 14 technologies and higher garrison defense. Durable, but much less developmental progress.
- 20261018T040745_ac70d969: confirmed defeat at 598 turns. Three cities and eleven technologies at both turns 300 and 400. This is a clear example of why a long life and a strong trajectory are different outcomes.

## Next controlled experiment

Use identical saved starts, frozen code, and the same turn horizon to compare Balanced with one narrowly changed expansion policy. Include both pressured and quiet starts, classified using initial decoded geography and early threat observations without claiming those proxies measure personality. Change only the safe-second-city priority, retain existing defense/support constraints, and evaluate at turns 100, 200 and 300: survival, city/population growth, technologies, disorder, city losses and technical failures. Run multiple replicates because the existing A/A experiments reveal execution variability. Keep whole-profile Science comparisons separate from this single-rule test.

The working hypothesis is: breathing room buys time, and safe expansion converts time into a stronger civilization. The current observational data cannot apportion how much of the benefit comes from geography versus decisions.

Reproduce: analyze_long_runs.py reads build/long-run-inventory.json, generated with evaluate.load_runs('batches'). Machine-readable checkpoint data: build/long-run-analysis.json. This report is local and has not been published to the website.
