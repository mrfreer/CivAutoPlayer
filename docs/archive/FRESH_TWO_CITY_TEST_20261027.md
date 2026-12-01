# Fresh-game two-city capture test — October 27, 2026

The user requested reproducing the Berlin behavior in a genuinely new game, aiming for two city captures. This is a bounded replication attempt, not a promise of success or a controlled policy ranking.

## What the Berlin recording actually showed

Run `20261027T164830_17df8098` was an ordinary Prince new game with the Surprise Attack personality and bot seed 120002. At the Berlin engagement, Catapults #5 and #7 received consecutive opportunistic attack orders from (33,38) into (33,39). The first order included a treaty-break confirmation. Decoded city ownership then changed from the Germans (3) to us (1), at native tick 225 / 500 AD. The empire went from three cities to four. The capture-security/campaign records marked Berlin secured ten turns later, at tick 235.

A second campaign was planned at tick 265 against another city. The run ended with an emissary stall at tick 272. That does not prove the next city would have fallen, but the existing controller already supports continuing after securing the first capture. We therefore reuse the successful profile and the verified emissary repair before adding more speculative strategy changes.

Machine-readable extraction: `build/berlin-capture-playbook.json`. Attack-order records alone are not combat proof; the original capture also has a decoded ownership change and campaign capture/security evidence.

## New experiment

- One worker at a time, Surprise Attack, Prince, ordinary fresh world generation. The initial two-worker launch was blocked before any games started when available commit memory fell below its reserve. Reducing to one worker keeps a larger memory reserve without closing user applications.
- Maximum four attempts total, 500 native turns per attempt, three-hour overall deadline. Started October 27 at approximately 5:16 p.m. Eastern, deadline approximately 8:16 p.m. Eastern. Technical failures and defeats remain distinct and may use the remaining fresh-attempt budget.
- First bot seed 120002 matches the Berlin run's tie-breaking/surprise-roll seed. The game's world RNG is uncontrolled: this cannot reproduce Berlin's exact map, neighbors or outcome. Subsequent attempts use incremented bot seeds.
- Each worker has private game files and OCR state. No SVE/MAP files are supplied, no RAM is written, rivals are not weakened, and no resources are added.
- Use verified Windows package `20261027T201447Z` with the emissary fix. Learned destination ranking and the unsuccessful donor-safety trial stay off. No model is loaded or trained.
- Target: two distinct first acquisitions from another civilization within one episode. Founding, tribal villages, barbarian owner zero, and recaptures of cities already ours in that episode do not add goal cities. Captures never pool across games.
- Record recent attack orders and armed-unit presence alongside decoded ownership transfers. These are corroborating context, not independent combat video; armed-unit presence alone does not establish how a city changed hands. Review the event trace before attributing a conquest to a particular attack.
- Capture count and retention are separate milestones. Automatic early stop requires one game to hold at least two corroborated captures over ten consecutive observed native ticks. Gaps or losses reset that retention window. Otherwise stop at time, attempt or resource limits. This objective is not a Civilization victory.

## Status and controls

The fresh game was verified running with metadata `new_game_requested`, profile `surprise-attack`, seed 120002, no model and no saved-start comparison. It had progressed beyond the opening turns when this launch note was written.

Receipt/progress: `build/fresh-two-city-session.json`.
Current recording root: `batches/fresh-two-city-20261027T211605Z`.
Goal proof, if reached: the recording root's `GOAL_REACHED.json`.
Stop: run `Stop Fresh Capture Test.ps1`, or create a `STOP` file in the recording root.
Controller: `launch_fresh_two_cities.py`; read-only observer: `capture_objective.py`.

The observer and supervised-runner checks passed 24 targeted tests, covering founding/tribal exclusions, recaptures, single-game isolation, missing clocks, capture versus retention, and gap/loss resets. The game executable is the already audited emissary-fix build; this experiment changes no strategy code in it. All records remain local. The server game and website are unchanged.
