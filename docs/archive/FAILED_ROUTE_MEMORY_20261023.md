# Failed-route memory

The two 100-turn memory-identification replays completed, but explorers repeatedly
targeted frontier (58, 20). Across those runs the logs contained 35 rejected moves.
The existing directed-edge guard expired after only two turns.

The new guard remembers an unsuccessful directed edge for eight turns. Rejections
after retry increase that interval to 16, 32 and at most 64 turns. It retains recent
retry history for 128 turns. A verified position change clears that edge's history.
Other units and reverse approaches remain independent; this does not ban a tile.

The exploration planner also records which target an attempted step belonged to.
Three confirmed failed approaches within 20 turns suppress that target for 20 turns,
including for other explorers. Other targets remain eligible, and routes can still
pass through the temporarily suppressed target square. A stale plan or a different
direction cannot count against its target. This applies to ordinary exploration
and siege forward exploration. Existing identified-unit and popup guards remain.

Failures are recorded as `route_edge_rejected` and `exploration_route_rejected`
events, including origin, destination/target, turn, unit ID and any target cooldown.
Planner memory lasts for the game process; logs remain on disk. It is not loaded
into unrelated new games.

Validation: all 439 regression tests passed, including the new cross-turn expiry,
repeat-backoff, successful-movement reset, alternating-approach frontier cooldown,
stale-order rejection and actual Bot.act failure-recording checks. The rebuilt
executable passed all 16 offline screen checks. No longer live replay of this
new route policy has run yet, so its gameplay benefit is still unmeasured.

The local package is `build/CivAutoPlayer-Windows-20261023T180448Z.zip`.
Its executable is `dist-route-memory/Civ Auto Player.exe`. The latest worker and
offense candidate receipts now select this package for future desktop launches.
The original memory-selection candidate receipt remains as historical evidence.
No remote deployment or game-data upload was performed.
