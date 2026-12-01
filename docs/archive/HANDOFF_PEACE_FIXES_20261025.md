# City handoffs and aggressive campaign agreements

## Problems found from the one-hour batch

The three terminal identity bursts contain old/blank/new panel transitions. The step dispatcher cleared only the legacy instability timer when entering a menu; the newer shared acquisition deadline survived. Time spent in city UI could therefore count against the next unit, and an overdue Wait could be followed by a stop before it had time to work.

Entering a non-playable UI scene now clears the complete acquisition state, retry signature and exhaustion counters without reporting a successful unit identification. A Wait recovery gets at least fifteen seconds after the actual Wait, while continuous map identification failures remain bounded. No movement or fortification is sent from a transitioning capture.

The saved Find City failures were also affected by retry history persisting across legitimate visits with unchanged game state. Find City now verifies the typed name, waits for the overlay to close and the camera to center, and verifies the opened city title. Only a proven departure renews that dialog's Enter allowance. Text is entered more slowly and incomplete input is cancelled rather than confirmed. The native test exposed and repaired an additional race: the text box can disappear before the camera centers.

A committed unit production overlay may receive one Escape only after its city, selected build and decoded production agree. The build is rechecked afterward. Persistent or unverified menus remain bounded; a blank repaint cannot renew the Enter budget. This addresses the remaining Catapult-overlay path without relaxing the global confirmation guard.

## Campaign cancellation

The previous refusal recognized one whole-dialog bitmap and required an attacker already assigned. Actual failed campaigns included empty assemblies that accepted peace while recruiting. They also accepted technology exchanges and extortion demands before withdrawing because the rival became peaceful.

An active army-aggressive or surprise-attack campaign now uses verified negative reply prefixes and treaty word contracts. The prefix matching handles changing technology names, tribute amounts and third-party civilizations without a full-screen template for each permutation. Four observed treaty-font families and independently labelled refusal prefixes cover all nineteen distinct two-choice forms recorded around the previous withdrawals. Requests to cancel third-party peace are declined rather than blindly accepted. The controller-level test verifies that the refusal is actually confirmed, not merely returned by the classifier.

Outside an active aggressive campaign, including Builder and Science policy, the existing peaceful choices remain. Unseen reply wording still uses the baseline policy; arbitrary unknown dialogue is not guessed. Existing campaign budgets, home guards and retreat checks remain. The earlier bounded surprise authorization mechanism is unchanged.

## Validation

- 512 regression tests passed.
- Frozen screenshot audit: 37/37.
- All three exact saved handoff bursts were replayed with their final memory snapshots: no stale orders were sent, and stable follow-up captures passed the selection consistency checks. This is a capture/dispatcher replay, not a native strategic replay of the failed games.
- All nineteen distinct recorded agreement forms choose a verified refusal in aggressive-campaign context. Evidence: build/handoff-peace-dialog-replay.json.
- Disposable native saved-game test: four repeated Find City visits with stale timers injected, followed by two verified production visits. Correct city opening and timer clearing passed. Evidence: build/handoff-peace-probe-latest.json.
- Final packaged ten-turn Science smoke: build/handoff-peace-smoke-latest.json.

The frozen main module was compared against the current source's normalized compiled code. Package files and archive are manifest/hash checked. No long batch, upload, remote deployment or model training was started. A future ordinary batch is still needed to establish whether aggressive armies keep their wars and capture cities more often. The historical divide-by-zero engine issue remains unresolved.
