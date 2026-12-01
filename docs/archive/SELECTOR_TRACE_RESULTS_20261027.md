# Unreadable unit selector trace

The diagnostic replay finished three exact native turns from the later saved
position with the original bot seed. It captured three unreadable selector cases.
No gameplay or selector-acceptance rules were changed. All 28 focused diagnostic,
selector and quick-identification tests passed on the final diagnostic helper.

| Case | Native turn | Raw owner / displayed / cursor | Visible panel | Following full identification |
| --- | ---: | --- | --- | --- |
| 0 | 200 | 2 / 8 / 8 | Blank active-unit text | Rejected changing selection, 0.53 seconds |
| 1 | 201 | -3988 / 879 / 6 | Roman Phalanx, Moves: 0 | Valid own selector 1 / 6 / 6 afterward; scene changed, 1.43 seconds |
| 2 | 202 | 2992 / 1444 / 23 | Blank active-unit text | Own selector returned but displayed/cursor disagreed, 1.05 seconds |

The first case is a valid selector for another civilization during an apparent
AI/selection transition. The other two contain out-of-range owner values and
inconsistent unit fields while the visible panel is empty or exhausted. Static
game-table layout checks passed in all cases. These are not evidence that the
bot should trust one of the disagreeing fields. They are consistent with reads
during a transition; the trace does not establish whether out-of-range fields
are transiently reused by the game or reflect a torn asynchronous read.

All three full fallbacks returned selection_changed rather than accepting an
identity. Their combined measured duration was 3.01 seconds.
One later read recovered a fully consistent own ID. No rejection rule was weakened.

## Timing evidence

The controller recorded about 198.19 seconds inside 75 steps. Its 1,005 explicit
sleep calls consumed 114.26 seconds. Unit-selection reads took 21.50 seconds
(32 calls), including 7.53 seconds inside 14 full blink/localization bursts.
Capture calls took 3.75 seconds (568 calls), snapshot calls 0.096 seconds (936
calls), and military/Settler planning calls about 1.08 seconds combined.
**These are nested, overlapping wall timings; do not add them.** Initial city
management after loading is included. Instrumentation and source execution can
change timing and trajectories, so these are diagnostic observations, not a
speedup estimate. The replay recorded 18 verified quick reads and 14 full bursts.

## Historical evidence and next step

The original two runs had 27 unreadable quick fallbacks: ten early, seventeen
later. All ten early cases followed movement by 0.23–0.29 seconds and had a clock
advance within the next eight events. Sixteen of seventeen later cases occurred
within a second of an input. Their original logs lack raw bytes at the exact
fallback, so their causes cannot all be assigned from this three-case replay.

The next targeted change should be a bounded unit-readiness gate: when fresh
panel/memory evidence shows no active own unit or an exhausted transition,
refresh scene/clock/selector state instead of immediately collecting a full blink
burst. Do not send a guessed unit order; handle dialogs and native-turn limits
normally. Test that gate separately. For larger speed gains, time the individual
city/menu waits and replace only those supported by a verified completion event.
These three wasted fallbacks account for only about three seconds in this replay,
so removing them alone is unlikely to yield a large overall improvement.

Raw trace: C:\Users\David\Downloads\CivAutoPlayer\comparisons\selector-trace-20261028T023622Z
Screenshots: unreadable-00.png, unreadable-01.png, unreadable-02.png in that folder.
Machine-readable analysis: build/selector-trace-analysis.json.
The raw records and original broad reason labels are preserved; the final
read-only helper additionally distinguishes an out-of-range owner.
No server deployment, game-memory writes, policy promotion or uploads occurred.
