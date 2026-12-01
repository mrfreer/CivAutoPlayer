# The seven-city Balanced Bot: expansion, stagnation, and survival

Reviewed October 22, 2026. This is one run, not a controlled test of the Balanced personality. The 56 games lasting at least 400 completed turns are a separate aggregate across all four personalities. The Science run that captured Oryx and Heliopolis is another episode.

## Identity and outcome

- Balanced Bot, rules only; no model requests. Episode `20261022T040344_36af9ef8`, worker 03, attempt 0005, V18.
- Ran approximately 93 minutes, from 12:03 to 1:36 a.m. Eastern on October 22.
- Stopped after 415 completed turns on `unit_identity_unresolved`. The last observed state is turn 416, 1877 AD; four cities remained. This is a technical interruption, not a confirmed defeat or victory.
- Source: [original summary](C:/Users/David/Downloads/CivAutoPlayer/batches/attacking-12hour-20261022T024018Z/worker-03/trials/attempt-0005/episodes/20261022T040344_36af9ef8/summary.json), [console log](C:/Users/David/Downloads/CivAutoPlayer/batches/attacking-12hour-20261022T024018Z/worker-03/trials/attempt-0005/bot.log), [structured analysis](C:/Users/David/Downloads/CivAutoPlayer/build/seven-city-case-study-20261022.json).

## Growth and decline

The empire reached seven cities at observed turn 272 (1330 AD), and remained at seven through turn 368 (1808 AD): 97 observed turns. Its maximum combined city size was 47. All simultaneously owned cities were at least five wrapped Chebyshev map squares apart at the reviewed checkpoints; the settlements were not packed immediately beside each other.

| Observation | Year | Cities | Combined city size | Technologies | Decoded units | Gold | Science allocation |
|---|---|---:|---:|---:|---:|---:|---:|
| Turn 50 | 2980 BC | 1 | 3 | 6 | 3 | 40 | 90% |
| Turn 100 | 1800 BC | 2 | 7 | 11 | 3 | 40 | 90% |
| Turn 200 | 220 AD | 3 | 16 | 18 | 8 | 53 | 60% |
| First seven cities | 1330 AD | 7 | 28 | 21 | 14 | 468 | 60% |
| Turn 300 | 1555 AD | 7 | 37 | 22 | 17 | 491 | 0% |
| Turn 400 | 1861 AD | 5 | 33 | 22 | 19 | 8 | 0% |
| Last observation | 1877 AD | 4 | 27 | 22 | 17 | 36 | 0% |

Combined city size is a sum of city sizes, not population in people. Unit counts come from a decoder with hidden-unit caching and can overstate surviving units after losses.

## Every city record

There were nine observed city gains and five losses, ending at four. Caesarea was destroyed and Carthage was later founded on the same site, so these are nine city records across eight locations. Console founding commands corroborate the expansion sequence; none of the gains is recorded as an enemy-city capture.

| City | Location | First observed owned | First observed loss | Last status |
|---|---|---|---|---|
| Rome | (34, 23) | T2, 3980 BC | T403, 1864 AD | Ownership changed to civilization 2 |
| Caesarea | (29, 21) | T48, 3040 BC | T49, 3000 BC | Destroyed / no city owner recorded |
| Carthage | (29, 21) | T71, 2360 BC | T194, 100 AD | Ownership changed to civilization 6 |
| Nicopolis | (31, 14) | T130, 1200 BC | T369, 1810 AD | Ownership changed to civilization 3 |
| Byzantium | (35, 9) | T166, 480 BC | — | Still owned |
| Brundisium | (38, 14) | T215, 520 AD | — | Still owned |
| Syracuse | (26, 16) | T242, 1030 AD | T383, 1838 AD | Ownership changed to civilization 6 |
| Antioch | (25, 10) | T247, 1080 AD | — | Still owned |
| Palmyra | (41, 6) | T272, 1330 AD | — | Still owned |

The console identifies nearby Greek Militia when undefended size-one Caesarea disappears. Later losses include Carthage, Nicopolis, Syracuse and the original capital Rome. Four northern cities—Byzantium, Brundisium, Antioch and Palmyra—survived to the technical stop.

## What worked

1. **Repeated expansion and recovery.** The bot continued founding cities after early losses rather than staying at one city. It replaced the destroyed early settlement and subsequently expanded northward.
2. **Early government and research.** Monarchy was first observed as the government at turn 25, 3520 BC. Technologies rose from two to 11 by turn 100 and 21 when the seventh city appeared.
3. **A durable seven-city phase.** The peak lasted 97 turns rather than appearing in just one transient sample. Most reviewed checkpoints had a decoded garrison in every city.
4. **Diplomacy provided some progress.** There were 24 recorded meeting windows; the empire gained four advances across those windows. These observations do not establish that every gain was a technology trade. Gold decreased by a total of 111 across meeting windows, which is not proof that all 111 was tribute.
5. **Survival despite nearby rivals.** At turn 50 the hostile-unit diagnostic already showed two armed units within six squares of our cities. The diplomacy log later recorded as many as eight rival military units within four squares. This was not an entirely isolated empire.

## What failed strategically

**Research stopped while the empire was still large.** The last new technology was Democracy at turn 285, 1460 AD. Science allocation reached zero by turn 296, 1535 AD, and stayed there through the final turn 416: 121 observed turns. The empire still had about 491 gold and seven cities at turn 300. Final rates were 60% luxuries, 40% taxes, 0% science; the console repeatedly reported disorder and attempts to raise taxes. The budget/disorder policy is a strong investigation target. The records establish the allocation and stagnation, not a proof that one budget change would prevent collapse.

**The military did not modernize or mount an assault.** Across all observations the only own unit types recorded were Militia, Phalanx and Settlers. There were no Catapult sightings and no city-attack inputs. One campaign was planned at turn 193 with zero attackers and one Phalanx escort; it withdrew the next turn with reason `target_unavailable_or_peace`. By the final observation nearby rivals included Riflemen, Cannon, Catapult and a Submarine.

**The road policy did not produce a connected empire here.** Every road-network observation reported zero connected city pairs, and there were no `city_road_assignment` or `city_road_completed` events. At seven cities the diagnostic reported seven separate components. That does not mean there were no individual road tiles; it means no city-to-city road connection was recorded.

**Expansion did not guarantee retention.** Nicopolis fell at turn 369, Syracuse at 383, and Rome at 403. The empire lost three of its seven peak cities before the technical stop. At turn 400 there were 21 hostile-unit records within the radius-six diagnostic.

**Some unit records need independent validation.** In the final snapshot four decoded Roman units were still reported on the Syracuse tile after ownership had changed to civilization 6. These could be stale hidden-unit cache entries; they are not evidence of four deployable defenders. The final screenshot clearly reads Roman Settlers with one move remaining, so the final identification problem cannot be explained solely by unreadable unit text.

## What the other long games tell us

Of the 56 attempts reaching 400 completed turns, 47 ended in confirmed defeat, seven in technical failure, one at a policy update, and one at the Hall of Fame. Their median peak was three cities. Long survival is useful progress, but is not a win measure. The personality counts were Builder 17, Science 14, Army Aggressive 13, Balanced 12; different opportunities and maps prevent ranking them from these counts.

For an exploratory same-version comparison, V18 had 44 runs reaching 400 turns and 74 confirmed defeats before 400. The turn-100 table excludes five early defeats that had no qualifying observation at turns 95–100.

| Turn-100 measure | Later reached 400 turns (44 runs) | Later defeated before 400 (69 observed at checkpoint) |
|---|---:|---:|
| Median cities | 2 | 1 |
| Median combined city size | 8 | 6 |
| Median technologies | 9 | 9 |
| Median decoded units | 3.5 | 3 |
| Median gold | 40 | 30 |
| Armed hostiles within diagnostic radius | 15/44 (34%) | 29/69 (42%) |

Early expansion is associated with longer survival in this sample. Technology counts at turn 100 do not distinguish these groups. The hostile-unit difference is modest and diplomacy-filtered; it cannot establish enemy starting distance or rule out map luck. Both groups have survivor-selection bias at the checkpoint.

All 56 long runs are catalogued in [the long-run index](C:/Users/David/Downloads/CivAutoPlayer/LONG_GAME_RUNS_20261022.md).

## Best next controlled comparisons

1. Compare the current budget policy with a policy that restores research after disorder and protects a feasible research allocation. Measure science-zero turns, treasury, disorder and new technologies, not just lifespan.
2. Verify road assignment activation, then compare city links on/off from identical saved starts. Measure actual connected pairs and reinforcement travel/arrival.
3. Compare defensive-only buildup with a modest Catapult allocation when the economy supports it. Measure completed attackers, attacks, captures and city retention.
4. Add captured-city/hidden-unit cache checks to the technical investigation. Avoid using cached unit counts as a success measure until validated.
Use the same starts and change one policy at a time. This episode has an uncontrolled game seed and no verified saved checkpoint in its episode folder; its logs alone cannot recreate the original map. No bots were started, no bot behavior was changed, and no data was uploaded for this review.
