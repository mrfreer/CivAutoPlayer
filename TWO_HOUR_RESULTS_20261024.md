# Twelve bots for two hours: October 24, 2026

The local batch ran from 7:16 p.m. to 9:16 p.m. Eastern, stopping automatically at its requested deadline. All twelve worker supervisors exited with code zero. Package: 20261024T231246Z. Data: batches/attacking-12hour-20261024T231613Z.

## Results

| Measure | Result |
|---|---:|
| Attempts, including deadline interruptions | 33 |
| Completed turns | 9,512 |
| Confirmed defeats | 16 |
| Confirmed victories | 0 |
| Technical failures before restart | 5 |
| Games interrupted at scheduled deadline | 12 |
| Attempts reaching 400 turns | 5 |
| Longest attempt | 551 turns, surprise-attack |
| Largest empire | 5 cities, reached by balanced and surprise-attack |
| Confirmed ownership captures | 0 |

The batch result files label the twelve batch_time_limit endings as technical_failure. They are intentional deadline interruptions and are separated here from the five actual technical failures. A long game is not necessarily a strong civilization: the 551-turn game peaked at two cities.

## Exploration now works in ordinary play

There were 14,620 exploration reviews. Boats received 3,812 exploration orders (3,362 Trireme, 450 Sail). Thirteen boarding events and eleven landed-scout events were observed; the landings occurred across nine attempts. This establishes live transport behavior beyond engineered fixtures. It does not prove that each landing reached a separate island or that naval exploration improved victory rate. One builder run expanded its recorded known map from nine tiles to 1,736. Revealed-map growth includes all sources, not scouts alone.

## Unit selection recovery is useful, but technical failures remain

All 154 Wait recovery events were followed by a recovery event and a new resolved-unit identity within fifteen seconds. These are actual ordinary-game recoveries, not proof that every one would otherwise have caused a terminal stall.

Five technical stops remained:

- Two unit_selection_unstable stops: balanced worker-04 attempt-0001 at 165 completed turns, and surprise-attack worker-12 attempt-0001 at 215.
- Two enter_stalled stops: science worker-10 attempt-0001 at 276 turns on the support warning "Caesarea can't support Settlers"; surprise-attack worker-12 attempt-0002 at 250 turns while confirming Carthage production during emergency buying.
- One watchdog_stall: science worker-10 attempt-0002 at 168 turns. It repeatedly entered Caesarea's production review, decided it was already building Phalanx, and sent Escape. This is a city-production loop distinct from the repaired unit-acquisition retry path.

No attempt ended with a recorded game-exited/divide-by-zero failure in this batch; this does not resolve that engine bug.

## Offense remains the weak link

Twenty-one campaigns were planned, but only two launched. There were three Catapult attack-order events: two army-aggressive campaign orders at turn 281 and one surprise-attack opportunistic order at turn 214. These record input, not confirmed successful combat. No observed same-location city ownership transition established a capture. City slot IDs can be reused after a city disappears, so changed ownership at a different location is excluded from captures.

Fourteen campaign withdrawals cited target_unavailable_or_peace, two cited staging_city_lost, and one cited escort_lost_or_force_outmatched. The key strategic gap is getting from assembling a force to a sustained attack. There were also 203 local counterattack orders. Emergency purchases funded eleven defender builds for 348 gold, all verified by the purchase mechanism; these are funded production, not proof of deployed guards or a survival advantage.

## Next priorities

1. Fix the repeated already-building production review and the two remaining confirmation-dialog failures.
2. Examine the two remaining identity stops using their saved frame bundles.
3. Improve campaign target and peace-state handling so forces assemble for viable targets, then measure attacks and captures in another test.

These independent fresh maps are an operational soak, not a controlled comparison. The sample sizes and map differences do not establish a winning bot personality. All game records stayed local.
