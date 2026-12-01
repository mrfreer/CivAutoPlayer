# Ordinary Science game: recurring exploration

Run: batches/single-science-diagnostic-20261024T223941Z. Package: 20261024T223351Z. One fresh Prince game; local evaluation only.

## Result

The supervisor stopped this attempt after 906 seconds (about 15 minutes) for watchdog_stall, after 96 completed turns. Turn 97 was observed at 2080 BC. This was neither a confirmed defeat nor completion of the 500-turn/one-hour test. The bot summary says user_stop because the supervisor used the stop mechanism; result.json supplies the actual watchdog reason. No restart was configured.

## Exploration evidence

- 159 exploration reviews covered all 97 observed turns.
- Recorded known tiles grew from 9 to 294; this is total revealed-map growth, not a scout-only attribution.
- 93 explorer order log entries; two Militia scouts were active in the later turns.
- A spare Militia in Caesarea was assigned and verified awake on turn 74.
- Eight rejected exploration edges were recorded; later observations show both scouts moved onward from their blocked positions.
- Final land state remained pending, with 88 land frontiers, 82 currently reachable. The bot did not incorrectly mark exploration finished.

## Empire and limits

Two cities, combined size six, seven known technologies (six gained), six units, 39 gold, no disorder at the final observation. Rome had Militia and Phalanx; Caesarea had a Phalanx while its spare Militia explored. No ships were built or naval mission events recorded; Map Making had not been acquired. Ordinary-game naval exploration remains unvalidated by this attempt.

## Technical issue

The final action changed Rome production to Settlers and verified production code zero, followed by Escape at 18:51:49. No further events until the watchdog stop roughly three minutes later. Final saved frames show an ordinary map with a Militia information panel, rather than a crash dialog. The exact blocking code path is not established; investigate the transition back from city production to unit processing and obtain stack diagnostics before another long test. Earlier identity evidence at turn 64 recovered and does not by itself explain the terminal stall.

This single independent-map run validates recurring land exploration behavior, not a comparative improvement in win rate or empire strength.
