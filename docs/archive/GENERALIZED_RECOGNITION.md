# Screen families and verified dialog actions

The twelve no-turn-cap games exposed three shared controller defects, rather
than twelve unrelated leader variants:

1. Yellow parchment uses a darker selected fill. The old cream-only detector
   interpreted unselected rows as selected. Highlights are now measured against
   the scene's own paper palette; ambiguous highlights are rejected.
2. Narration can be dark red. Hashing only black pixels made different
   narration pages identical. Progress now tracks dark text shapes, excluding
   portraits and highlight colors. Dialog waits ignore portrait animation.
3. A new pale greeting variant failed an exact-artwork test. Diplomacy now
   requires the shared warm paper box, straight enclosing rules, and decorated
   side rails, independent of leader, portrait, and exact palette.

After navigation, the controller polls for the intended highlight before Enter.
A changed dialog is inspected afresh. Unknown answer text and ambiguous
selections retain bounded stop behavior; there is no generic confirmation key.
Existing answer recognition is still limited to supported text/font families.

The installed game's `KING.TXT` defines `*ARCH` as an epilogue. Its `ARCH.PIC`
artwork is compared over four spatial regions below variable narration, with
small color tolerance and a 96% minimum agreement in each region. The asset is
bundled into the executable. Missing assets disable this recognition. Two
observations separated by at least one second identify `defeat` with
`confirmed_defeat`, using the user's explicit confirmation that this scene
means we lost. Its visual evidence is retained in the episode summary. These
defeats count as completed games. The three corresponding old episodes have
human-evidence outcome annotations; their original summaries/logs are preserved.

Regression coverage includes all twelve long-run terminal screens, previous
fixtures, unseen palette shifts, portrait replacement, red/black text changes,
all three highlight positions, delayed selection updates, ambiguous highlights,
unrelated/partial artwork, missing assets, and episode/batch outcome handling.
162 automated tests and 45 labelled replay cases pass. The earlier 193-frame
failure audit is also replayed into `build/generalized-corpus.json`.

Final-build live validation: `batches/parallel-test-20261017-114806`.
Both workers completed 150 turns (`turn_limit`) in 297.35 and 556.59 seconds,
with zero control or state-decode errors. Worker 1 made eight diplomatic
choices across two encounters and returned to gameplay. These are bounded
controller checks, not two completed games or proof of all-screen coverage.
The preliminary check in `parallel-test-20261017-114523` was deliberately
stopped to validate the final build with the corrected defeat interpretation.

Build: `dist-generalized-final/Civ Auto Player.exe`.
This approach generalizes screen layout and control rules; it does not promise
recognition of every previously unseen game screen or reliable victory detection.
