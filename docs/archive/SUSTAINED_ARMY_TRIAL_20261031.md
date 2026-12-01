# Sustained military production trial — October 31

Local experimental executable: `dist-sustained-army/Civ Auto Player.exe`. The stable worker package and website's server bot are unchanged.

## Hypothesis and changes

The current aggressive policy can launch with one attacker and one escort. The `sustained_army` variant requests an empire pool of four attackers and two surplus escort candidates before/without discovering a target, and requires at least four attackers plus two escorts for a campaign launch.

For proactive production it ranks eligible quiet cities by size, then city ID, and designates one producer. Size is a capacity proxy, not measured shield output. Cities must be at least size two, retain their required home guards, have support capacity and avoid disorder/nearby hostiles. Existing early-founder and first-scout priorities remain ahead of the proactive army request. Existing invested-project protection remains. Explicit campaign demand can recruit production from other nearby cities.

Living and other cities' queued attackers count toward the budget; the currently reconsidered city's production is not double-counted as an already committed replacement. Scouts and stale cached identities do not satisfy the army quota. Surplus city defenders and field defenders count as escort candidates, while each city's required guards remain reserved. Queued defenders filling a missing home guard do not count as spare escorts. Exact campaign assembly, activation, location and home-garrison checks remain necessary before launch.

After losses reduce the pool, production demand reopens. Replacements provide reserves for subsequent assembly; this variant does not guarantee reinforcements can join a party already marching. The existing 50-turn assembly budget and eight-turn no-progress withdrawal remain shared. The control retains its prior behavior.

## Comparison

- Two familiar archived ordinary starts, each with A/B matched saves, maps, initial glyphs, build, emulator and bot seed.
- Four games: current Army Aggressive versus sustained Army Aggressive. No new surprise-attack authorization is introduced.
- 200 elapsed native turns per arm, paired seeds 24011 and 24012. Map 1 A/B, map 2 B/A.
- Two concurrent workers if at least 3 GiB commit reserve, otherwise one with at least 2 GiB. Desktop capacity allowed two at launch.
- Per-game 90-minute cap; five-minute native-progress watchdog; overall planned maximum roughly three hours with two workers, plus cleanup. No automatic retries of failures.
- Primary: combat-corroborated distinct enemy-city conquests still held at the endpoint. Founding, huts, barbarian-city acquisitions and repeat recaptures are not additional conquests.
- Pilot gate: both pairs valid, no worse retained-conquest count on either map, a higher total retained count with at least one candidate conquest, no survival regression, no greater than 10% city-turn regression and existing population/technology safeguards at turns 100/200. Zero conquests cannot pass the offensive objective.
- Diagnostics: proactive selections, budget evidence, peak observed attackers, parties actually launched, attack orders, withdrawals and decoded member disappearances. Orders are not verified combat; disappearances are not proven combat losses. Raw ownership evidence accompanies capture claims.

Both arms share normal timing, current founder policy, roster backoff and production explanations. Actual-founder counting and the menu OCR cache are off. Two maps are exploratory evidence, not an independent holdout or statistical proof. Later trajectories may diverge. Reaching force targets without launch/capture is a mechanism result, not a successful offensive strategy.

## Validation and operation

All **727 regression tests passed** (`build/sustained-army-full-tests.log`). The 376 recorded baseline production contexts retained identical choices. Focused tests cover proactive requests without a target, queued/live budget limits, replacement demand, home-guard reservation, unsafe/full producer rejection, stale/scout exclusions, early founder/defense priority and actual recruitment/launch of a four-attacker/two-escort party while leaving two home defenders. The frozen binary matches 13 audited source modules (`build/sustained-army-build-audit.json`).

The hidden desktop runner is launched. `build/sustained-army-trial-latest.json` points to its run directory. That root contains `protocol.json`, frozen controller/evaluator sources, per-map plans, raw episodes, and automatic final scorecards/`REPORT.md`. Create `STOP` in that root to stop only its owned workers. The runner keeps Windows awake; keep the computer plugged in, signed in, unlocked and with the lid open for screen capture. No attendance is required during play.

No game-data uploads, model training, server deployment or automatic stable-policy promotion occur.
