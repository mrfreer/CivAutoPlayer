# One-hour desktop batch: October 24–25, 2026

Batch: batches/attacking-12hour-20261025T022459Z. Local time: October 24, 10:24:59 p.m. to 11:25:03 p.m. Eastern. All twelve supervisors exited normally at the deadline. Package 20261025T013402Z; campaign_commitment_v19. No uploads.

## Results

- 33 attempts, including seven startup interruptions associated with minimized windows.
- 6,168 completed turns.
- Eight confirmed defeats; twelve games interrupted at the scheduled deadline.
- Six later technical stops: three unit_selection_unstable, two enter_stalled in Find City, one production_stalled in a Catapult menu.
- Longest attempt: balanced worker-09, 459 turns, four cities, still running at the deadline.
- Largest empire: four cities. Zero confirmed victories, captures, campaign launches, or city attack-order events.

The seven startup interruptions comprise six fatal errors whose tracebacks explicitly say Empty DOSBox client, plus one zero-turn game-options confirmation stop after repeated empty-client errors. Minimized DOSBox windows had zero-sized drawable clients. They were restored and affected workers restarted. These startup interruptions are separated from the six subsequent gameplay/control failures above.

## What worked

Forty unchanged Phalanx production decisions were confirmed and verified in memory. No watchdog_stall occurred. This supports the specific repair to mandatory production confirmation, although a separate Catapult production guard failure remains.

The observed-terrain identification fallback resolved 88 unit/turn identifications. Other methods resolved 7,002 identities through city anchors, 2,378 through unique candidates, and thirty through stack selection. Of 76 Wait recovery attempts, 75 were followed by a recovery event. These counts establish live use, not the number of crashes that would otherwise have occurred.

Fourteen worker jobs were observed through state changes. Ships made five observed boarding events and four landing events. Naval orders included both Triremes and Sails.

## What failed

Twelve campaigns were planned; nine withdrew because the target became peaceful and one because the target was missing. No campaign launched and no city attack-order event was recorded. The campaign follow-through changes have not demonstrated a strategic improvement.

All five surprise opportunity rolls declined authorization. Consequently the new extended commitment window was not exercised in this batch; absence of surprise attacks does not independently invalidate that mechanism. The peace-negotiation path remains a practical blocker for ordinary aggressive campaigns.

Three unit-selection stops occurred immediately after city production handling. The newly reserved terminal evidence folders contain the final raw snapshots and capture bursts. Their recorded reason is selection_changed; bursts show transitions between blank/old/new panels, rather than simply an unrecognizable static unit sprite. This makes selection handoff/timer handling the next focused investigation. The shared acquisition timer's interaction with city-menu transitions warrants checking before another batch.

Two Find City confirmation stops and one Catapult production-confirmation stop also need investigation. No attempt ended with a recorded game-exited/divide-by-zero failure; the historical engine bug remains unresolved.

## Interpretation and next step

Technical fixes have concrete live evidence, but technical reliability and campaign execution are not solved. Next: repair the city-menu-to-unit handoff using the new terminal snapshots, inspect Find City and repeated production confirmation, and reproduce the peace-acceptance path in a short prepared campaign test. Repeat a large batch after those focused checks. Independent maps and startup disruption prevent a controlled ranking of personalities or a reliable before/after win-rate claim.

Machine-readable aggregation: build/one-hour-results-20261025.json.
