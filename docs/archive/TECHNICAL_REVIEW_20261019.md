# Technical review — October 19, 2026

The reviewed collector snapshot contained 179 recordings and 20 finalized
technical failures: seven acknowledgement stalls, six unrecognized idle
screens, three unknown fullscreen displays, two unreadable production titles,
and two historical Wine setup failures. These counts cover the saved snapshot,
not a measured failure rate for the latest binary.

Recent logs show a concrete false stop: identical rival-spaceship announcements
appeared on separate turns, but the acknowledgement guard retained its attempt
count across intervening gameplay. The third encounter triggered
`acknowledgement_stalled` despite genuine progress between notices.

The guard now resets only after a verified map with neither a popup nor an
acknowledgement prompt. A fade does not reset it; an unchanged page still gets
at most two confirmation attempts. Idle diagnostics now save the exact frame
used for the decision, instead of taking a later screenshot that may show a
different screen.

Validation: 47 targeted tests and the full 253-test suite passed. The frozen
executable also passed a four-screen offline audit of real saved captures,
without opening or controlling a game. This is not yet live late-game proof.

Build: `dist-maintenance/Civ Auto Player.exe`.
SHA256: `ccba116b8e8b1f6a02c01254e98b9e93f2b7d0584abf826bd403db928f6953be`.
The same binary was installed atomically at the server's normal bot path for
its next game. The active game was not restarted: it was still progressing at
turn 81, with zero service restarts and no reported upload errors. A rollback
copy is `/opt/civ-wine/civbot-before-announcement-fix-20261019.exe`.

The twelve desktop batch workers still run their older executable. A future
ordinary desktop batch should use the maintenance build. The controlled A/A
experiment keeps its frozen executable; changing it midway would invalidate
the comparison. Its first pair matched and completed ten turns per replica;
the second position was progressing at review time.

Other idle/production/fullscreen failures still need investigation. The two
Wine setup failures predate successful server gameplay. Do not count confirmed
game defeats or turn-horizon finishes as technical failures or victories.
