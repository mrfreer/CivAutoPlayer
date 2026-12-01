# Learned reinforcement-priority results — October 27, 2026

The four local trial games are finished. Both A/B pairs had matching initial state fingerprints. Three runs reached the exact 20-native-tick horizon; one B run stopped technically at tick 8 (`emissary_stalled`). Only one pair is comparable through the full horizon. No stable bot package or server policy has been promoted.

## Results

A is existing empty-first, nearest-first routing. B preserves eligibility and empty-first priority, then ranks by the frozen learned capture-risk score.

| Pair | Arm | Elapsed ticks | Ending | Cities | Population | Gold | Choices changed by ML | Reinforcement arrivals |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| map-01 | A | 20 | turn_limit | 7 | 34 | 60 | 0 | 3 |
| map-01 | B | 8 | emissary_stalled | 7 | 28 | 25 | 2 | 2 |
| map-02 | B | 20 | turn_limit | 7 | 31 | 35 | 2 | 5 |
| map-02 | A | 20 | turn_limit | 8 | 39 | 126 | 0 | 5 |

For the complete pair (`map-02`), A retained eight cities, population 39 and gold 126; B retained seven cities, population 31 and gold 35. Both recorded five reinforcement arrivals and sixteen technologies. One start, two paired bot seeds, and a single fully completed pair cannot establish statistical superiority or a general effect. It is nevertheless a negative pilot for promoting this specific rule. The incomplete pair's final states are at different horizons and must not be compared as a fair 20-turn outcome.

## The treatment actually activated

The B runs made four choices different from current ordering, two in each run. These are routing decision records, not four independent reinforcements. Logs confirm the prepared Phalanx departed Coventry for Birmingham under B, instead of London under A; reinforcement arrivals were also recorded.

| Pair | Elapsed tick | Existing choice | Learned choice |
| --- | ---: | --- | --- |
| map-01 | 0 | London | Birmingham |
| map-01 | 7 | Nicopolis | London |
| map-02 | 0 | London | Birmingham |
| map-02 | 8 | Carthage | Coventry |

Coventry was captured in both B runs (at elapsed 7 and 9). This is consistent with a donor-safety weakness, but does not establish that the changed destination alone caused those losses. Other combat, production, support and routing outcomes also differ after the policies diverge. The late loss logs list only one observed Phalanx in Coventry; earlier static donor minimums are not a forward-looking safety guarantee.

## What we learned

1. **The ML-to-action connection works.** The trained model genuinely affects a game decision; this is beyond shadow scoring.
2. **A danger predictor is not a reinforcement-benefit predictor.** The most endangered recipient might be too far away, unsavable by one Phalanx, or a worse use of the unit than retaining it at the donor. The model was trained on observational capture labels, not causal outcomes of alternative moves.
3. **Static garrison counts are insufficient.** Preserve the existing minimums, then test a forward-looking donor veto using approaching enemy strength and likely travel time. Do not infer a validated causal benefit by merely rescoring hypothetical added/removed defenders.
4. **Destruction matters.** The logs include razed cities while the current ML target covers ownership captures and censors destruction. Broader verified city-loss labels are needed before calling it a complete city-survival model.
5. **The emissary blocker still damages experiments.** Its tick-8 technical stop invalidated one full-horizon pair. It is not a gameplay defeat.

Next recommendation: repair the emissary stall before a larger comparison, then test one explicit donor-safety change while retaining current recipient ordering. Keep the present ML priority opt-in. Add verified destruction labels as a separate model revision with frozen holdouts. No extra games, retraining or automatic deployment were started for this analysis.

## City-loss evidence

The following are chronicle messages decoded from game ownership/disappearance information, not independent video adjudication. Asterisks in unit descriptions indicate cached identity evidence; suspected upkeep-loss messages are not confirmed causes.

- map-01 A: 15:29:31   CHRONICLE 60 AD: LOST Nicopolis (size 3) to nobody (destroyed); defenders last turn: ['Militia*', 'Catapult*', 'Militia*', 'Phalanx*']; enemy units nearby: ['Barbarians Legion', 'Barbarians Sail', 'Zulus Chariot', 'Zulus Phalanx']
- map-01 A: 15:30:24   CHRONICLE 80 AD: LOST Birmingham (size 2) to nobody (destroyed); defenders last turn: ['Phalanx*']; enemy units nearby: ['Egyptians Cavalry']
- map-01 B: 15:41:38   CHRONICLE 140 AD: LOST Coventry (size 5) to Egyptians; defenders last turn: ['Phalanx*']; enemy units nearby: ['Egyptians Catapult', 'Egyptians Knights', 'Egyptians Legion']
- map-01 B: 15:41:38   CHRONICLE 140 AD: LOST Birmingham (size 3) to Egyptians; defenders last turn: ['Phalanx*', 'Phalanx*']; enemy units nearby: ['Egyptians Cavalry', 'Egyptians Legion', 'Egyptians Militia']
- map-02 B: 15:30:10   CHRONICLE 80 AD: LOST Nicopolis (size 2) to nobody (destroyed); defenders last turn: ['Militia*', 'Catapult*', 'Militia*', 'Phalanx*']; enemy units nearby: ['Barbarians Legion', 'Barbarians Sail', 'Zulus Chariot', 'Zulus Phalanx']
- map-02 B: 15:32:43   CHRONICLE 180 AD: LOST Coventry (size 5) to Egyptians; defenders last turn: ['Phalanx*']; enemy units nearby: ['Egyptians Catapult', 'Egyptians Legion']
- map-02 A: 15:41:47   CHRONICLE 140 AD: LOST Birmingham (size 2) to nobody (destroyed); defenders last turn: ['Phalanx*', 'Phalanx*', 'Phalanx*']; enemy units nearby: ['Egyptians Catapult', 'Egyptians Cavalry', 'Egyptians Knights', 'Egyptians Legion', 'Egyptians Militia']

Full machine-readable analysis: `C:\Users\David\Downloads\CivAutoPlayer\comparisons\learned-defense-priority-20261027T192609Z\RESULTS_ANALYSIS.json`. Build/source audit, frozen model, start preparation, protocols and per-game records remain in the trial folder. See `LEARNED_DEFENSE_PRIORITY_TEST_20261027.md` for launch details.
