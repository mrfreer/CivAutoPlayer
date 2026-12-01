# Capture-defense batch, stopped early October 24

The user stopped this batch at approximately 4:53 p.m. Eastern, after 3 hours
17 minutes. All 12 supervisors exited successfully and no DOSBox processes remained.
Final records are local in `batches/attacking-12hour-20261024T173620Z`.

## Results

| Measure | Result |
|---|---:|
| Attempts, including interrupted games | 71 |
| Completed turns | 21,290 |
| Confirmed defeats | 48 |
| Confirmed victories | 0 |
| Technical stops before restart | 11 |
| Attempts interrupted by the requested stop | 12 |
| Runs reaching at least 400 turns | 16 |
| Largest empire | 6 cities |
| Confirmed ownership captures | 0 |

The longest run lasted 560 turns but never exceeded one city. Longevity alone
remains a poor measure of civilization development. Twenty attempts never exceeded
one city, including short and interrupted runs.

## What worked and what remains unproven

Seven native defender purchases were verified by treasury debits and increased
production shields, spending 201 gold in total. All purchased builds were Phalanxes.
This establishes that the emergency buying mechanism operates in ordinary runs;
it does not establish a survival benefit or prove that every funded unit deployed.

There were no observed captures and no capture-security activation events.
Consequently, the captured-city garrison and reinforcement policy has no field
outcome evidence from this batch. It would be misleading to call capture retention
improved on these results.

## The main strategy bottleneck

The bots logged 51 campaign plans but only two launches, at turns 330 and 374.
One launched Army Aggressive group contained a Catapult and Phalanx; one Surprise
Attack group contained two Catapults and a Phalanx. There were two city-attack
orders, both from Surprise Attack bots, and two treaty-break menu orders.
Inputs are not confirmed successful combat or conquest.

Of 42 campaign withdrawal events, 30 cited `target_unavailable_or_peace`, eight
cited `staging_city_lost`, three exceeded the assembly budget and one cited losing
the escort or being outmatched. The combined target/peace label does not distinguish
its underlying causes. One Surprise Attack campaign withdrew on the same turn as
its treaty-break order. That is a useful focused replay case for checking whether
diplomacy, authorization and target validity agree.

There were also 4,613 rejected movement orders and 844 exploration target cooldowns.
These are event counts, not unique blocked routes. Moving siege units toward targets
still does not reliably become a sustained assault.

## Specific technical issues

- 40 purchase-quote read failures, four production-menu read failures and one
  unverified city visit. Unreadable quotes were not confirmed. Repeated failed
  purchase visits need better diagnostic capture and retry limits.
- Three acknowledgement stalls: screenshots show German, Mongol and Chinese
  spaceship announcements. These are recognized announcement scenes that failed
  to advance, rather than evidence of an unknown scene category.
- Three unit-identification/selection stops: two unstable selections and one
  unresolved identity.
- Three unrecognized idle-screen stops.
- Two exits to DOS. One screenshot explicitly shows Civilization's run-time error
  R6003, integer divide by zero; the other shows only the DOS prompt, so its cause
  is not established.
- A recorder fatal-error event occurred at the requested stop while an attempt
  was starting. Its supervisor outcome is `user_stop`; it is not an extra game failure.

## Recommended next experiment

Keep the bots stopped. Reproduce the campaign that withdrew immediately after a
treaty-break order, and follow one assembled force through target selection,
approach, battle and ownership verification. Separately replay purchase failures
and spaceship acknowledgements from saved diagnostics. Once these focused checks
pass, use matched saved starts to compare strategy changes before another broad soak.

This was an operational test on independent maps, not a controlled comparison;
differences from the previous overnight batch cannot be attributed to the defense
change alone. No results were uploaded and no model was trained.

Machine-readable audit: `build/capture-defense-20261024-analysis.json`.
Purchase events: `build/capture-defense-security-events.json`.
Campaign/purchase follow-up: `build/capture-defense-followup.json`.
