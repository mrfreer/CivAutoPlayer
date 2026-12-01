# Emissary progress repair — October 27, 2026

The identified false `emissary_stalled` path is repaired in the Windows bot/worker package. The previous release remains preserved in `build/pre-emissary-progress-candidate.json`; historical candidate receipts were not overwritten. The remote Wine worker and website were not deployed or restarted.

## Root causes and repair

The old local retry guard keyed every invitation as `receive emissary`. A new rival could inherit an earlier invitation's retry count when handlers advanced without another top-level step. Native-turn or focus cancellation could spend a retry before Enter was actually sent. Generic image changes could mistake animated map pixels for invitation progress.

Retry identity now includes recognized invitation text and the native game tick. The text signature excludes background map pixels and the Yes highlight. Cancelled inputs restore their retry budget. Verified departure requires two consecutive changed/absent prompt observations; one missing frame is insufficient. Verified leader scenes and invitation departure clear both local and shared semantic Enter history. Truly unchanged invitations retain the two-sent-attempt limit. Treaty/tribute choices are unchanged.

## Validation

- 590 regression tests passed, including new-nation and later-turn interactions, unsent input, verified scene departure, map animation, transient frames and genuinely stuck prompts.
- 38/38 frozen screen checks passed; all 22 saved stall frames were recognized, covering ten distinct invitation signatures.
- The formerly failing position, bot seed 9001, Science profile, experimental B rule and frozen model were replayed. It reached 20 exact native ticks, beyond the former tick-8 stop, processing 2 invitation inputs and 2 verified prompt transitions. Distinct invitations: 2. Semantic Enter-loop stops: 0. Ending: `turn_limit`.
- Live coverage limit: the original goal of three invitation transitions was not met; 2 occurred, including different nations. The original failed coverage assertion is retained. Functional horizon success and matching initial state are recorded separately; additional turn/cancelled-input coverage comes from deterministic saved-frame regressions rather than broad live sampling.
- Frozen bot/worker source parity, package manifest hashes, ZIP hash, worker startup and tested-bot identity passed.

This is reliability evidence, not a learned-defense strategy improvement. Learned defense stays off in ordinary games and its trained model is not bundled. The bounded replay finished and no long batch was restarted.

## Artifacts and scope

Windows release: `20261027T201447Z`.
Package: `C:\Users\David\Downloads\CivAutoPlayer\build\CivAutoPlayer-Windows-20261027T201447Z.zip`.
Replay: `C:\Users\David\Downloads\CivAutoPlayer\comparisons\emissary-progress-replay-20261027T200030Z`.
New receipt: `build/emissary-progress-candidate.json`.
Package audit: `build/emissary-progress-package-audit.json`.
Saved-screen audit: `build/emissary-progress-saved-screen-audit.json`.

All records stay local. The desktop launcher prefers this new fix receipt. The remote server still uses its existing build; no remote compatibility or rollout is claimed here.
