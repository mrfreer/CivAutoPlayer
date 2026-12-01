# Technical review — October 20, 2026

Review covers approximately the preceding 24 hours. Detailed desktop records,
archived server logs and the newest live server status were inspected. This is
an audit; original game classifications and binaries were not changed.

## Confirmed recurring failures

| Pattern | Confirmed affected runs | Evidence |
|---|---:|---|
| Settler repeats ineffective actions without advancing the turn | 6 | Four overnight desktop games, one server game, one saved-start comparison; repeated “unit not responding” and “keeps repeating the same move” messages |
| Production-review loop | 1 | Builder repeatedly opens Caesarea production, chooses Phalanx, observes it is already building Phalanx, then repeats until watchdog stop |
| Rival spaceship notice acknowledgement | 2 | Repeated notices and palette transitions, then acknowledgement_stalled; saved image explicitly reads “French build space ship.” |
| Unexpected game exit | 2 | DOS prompt after a failed GAME > FindCity lookup; temporal association is clear, causation remains unproven |

The six Settler runs are:
- Desktop: 20261020T000037_c96ba4cf, 20261020T062236_c6d65f43,
  20261020T041738_194c87ef, 20261020T035940_77adb34c.
- Server: 20261019T221751_4edc3a9c.
- Controlled comparison: 20261019T223006_3e0c8f0c.

These are behavior/interaction loops, not six independent unknown-screen cases.
The logs do not yet establish whether each Settler loop shares the same cause.
The production loop suggests a repeated no-op review should be bounded or
cooled down rather than reopening the city immediately.

## Interruptions and classification errors

The overnight desktop batch logged nine watchdog stops, two game exits, two
acknowledgement stalls and one unknown fullscreen stop (14 unexpected outer
results). Four watchdog stops clustered immediately after the verified
lid-triggered standby. They must not be counted as four independent bot bugs.
Another morning lid-triggered standby delayed scheduled shutdown; the four
batch_time_limit stops are scheduled interruptions, not bot failures.

The Science run 20261020T032040_58711cc7, recorded as unknown_fullscreen at
595 completed turns, actually shows the Civilization Hall of Fame. The first
entry identifies Caesar, Romans, to 2060 AD, with score 12 and rating 0%.
Its preceding log was at 2059 AD. This is evidence of an end-of-game result
screen, not an unexplained mid-game freeze, and does not establish a win.
End-of-game recognition and outcome classification need repair. Preserve the
original raw label until an explicit audited reclassification is implemented.

An older saved-start attempt, 20261019T211236_87b57b96, failed at startup.
The subsequent loader build already includes the title-screen repair; that
historical failure should not be presented as an unaddressed new regression.

## Current server health and misleading progress

Both collector and Wine game services are active. The newest attempt-0011
status and bot log advanced through turns 149, 150 and 151 around 16:49 UTC
(12:49 p.m. EDT). It was playing at 920 BC rather than stalled.

The control report showed turn 184 with an old timestamp from another attempt.
wine_runner.py overwrites its progress variable for every unsorted status path,
so the last filesystem entry is not necessarily the newest attempt. This is a
reporting bug and should select the newest valid status by timestamp/mtime.
No kernel out-of-memory kills appeared in the last-24-hour check. Routine ALSA
warnings were present in the headless server logs; those alone did not stop play.

Uploads previously failed because the collector crossed its disk reserve.
That storage issue has been addressed by local archival and summary-only
collection. Both services currently run, with about 1.5 GiB shown free by df.

## Priorities

1. General recovery for repeated unchanged unit actions: detect no progress,
   abandon/replan the assignment, verify the turn actually advances and bound retries.
2. Prevent repeated no-op city production reviews; investigate the FindCity/exit sequence.
3. Recognize and classify Hall of Fame/end-game screens; repair spaceship notice
   acknowledgement across rendering transitions.
4. Correct the server's selection of the current attempt for displayed progress.

All affected games used the earlier frozen runtime. The stronger early-expansion
build changes strategic priorities; it does not itself resolve these interaction bugs.
