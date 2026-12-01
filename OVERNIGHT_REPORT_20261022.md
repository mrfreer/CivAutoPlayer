# Desktop overnight report — October 21–22, 2026

The twelve-worker window ran from 6:59 p.m. to 6:59 a.m. Eastern. Two policy updates interrupted 23 attempts; the final deadline interrupted 12. All controllers finished, and no desktop game workers remained at review. Records stayed local.

**Main result: two Egyptian cities were captured in one ordinary Science-bot game.** Oryx fell to a Catapult/Legion campaign with a Phalanx escort; Catapult #9 later took Heliopolis through the new adjacent-city assault path. Both ownership changes were recorded. Oryx was also marked secured after defenders arrived. Both cities were subsequently lost to the Mongols, and that game ended in defeat.

| City | First observed owned by us | First observed lost |
|---|---|---|
| Oryx | Turn 306, 1530 AD | Turn 371, 1792 AD |
| Heliopolis | Turn 336, 1680 AD | Turn 340, 1700 AD |

Capture evidence: worker 04, attempt 0002, V18; episode `20261022T025846_4a8f6b6c`. The campaign capture event precedes the next periodic ownership observation by one turn. City-attack inputs are evidence of commands sent; ownership changes establish the captures.

## Scale and endings

- 390 attempts and 90,274 recorded completed turns.
- 159 confirmed defeats; 195 technical stops after visual review; one Hall of Fame game ending; 23 policy-update stops; 12 deadline stops.
- The raw runner labels 196 technical stops. The longest run (608 completed turns) actually reached the Hall of Fame in 2060 AD, score 31 and rating 1%. It was incorrectly labeled unknown_fullscreen. This is an endgame milestone, not a verified victory.
- 56 attempts reached at least 400 turns; maximum observed empire size was 7 cities. No confirmed game victory.

## Policy results

| Policy | Attempts | City-attack inputs | Catapult IDs seen outside home / seen | Median observed departure delay* |
|---|---:|---:|---:|---:|
| roster_committed_attack_v16 | 54 | 0 | 5/17 | 66 turns (5 samples) |
| prompt_siege_deployment_v17 | 72 | 0 | 41/47 | 1 turns (41 samples) |
| opportunistic_assault_v18 | 264 | 5 | 138/147 | 1 turns (134 samples) |

*Departure delay is first observation at home to first later observation outside home, among units for which both were observed. It is not an exact production-to-departure timestamp. Unit-slot reuse and hidden-unit decoding limit identity counts. Maps and segment durations differ; these are operational observations, not controlled estimates of superiority.

V18 produced all five distinct city-attack inputs: four by the capturing Science run and one by an aggressive bot. Those five inputs represent attacks on three enemy cities, with two captures. There were only six campaign launches across the full night (zero V16, two V17, four V18). Moving siege out worked; converting movement into assaults remains rare.

## Main problems

- Unit identification still dominates: 175 stops, approximately 90% of the 195 reviewed technical stops. The roster changes did not establish a reliability improvement.
- Other technical categories: seven watchdog stalls, three acknowledgement stalls, two game exits, two idle-screen failures, one production-highlight failure, and five remaining unknown-fullscreen failures.
- The five remaining unknown-fullscreen screenshots show two malformed/transitioning council screens, a city-founding animation, and two readable diplomacy prompts. These are concrete recognition/recovery targets.
- Nine campaign units were reobserved after an unconfirmed absence. This confirms that some missing readings are transient; it does not mean all losses are decoder errors.
- 119 of 390 attempts never exceeded one city. Expansion remains inconsistent.
- Capturing and holding are separate problems. The successful run lost both captured cities and its original capital. The opportunistic capture path needs particular scrutiny for immediate garrison and reinforcement handling.

## Recommended next work

1. Preserve the successful episode as a reproducible assault/capture regression, using any available original checkpoint; do not label a reconstructed or weakened scenario as ordinary-game success.
2. Add a capture-to-garrison response for opportunistic gains and test retention over the following turns.
3. Group the 175 identity failures by their saved panels and map views, then reproduce and fix the common cases.
4. Recognize the Hall of Fame as an ending and repair the specific council, founding-animation and diplomacy recognition failures.
5. Use short matched-position tests to measure assault arrival, actual attack inputs, captures, retention and technical interruption separately before drawing personality comparisons.

Detailed machine-readable evidence: `build/overnight-20261022-analysis.json`. Original summaries and logs have not been relabeled or modified.
