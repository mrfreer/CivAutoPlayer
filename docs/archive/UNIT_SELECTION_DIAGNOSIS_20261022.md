# Unit selection: evidence and stable acquisition

October 23 follow-up: crosschecked memory selectors have now been discovered
and implemented for the supported game profile. See
`MEMORY_UNIT_IDENTIFICATION_20261023.md` for the new evidence, guards and limits.
The investigation below records the earlier October 22 state.

The October 21–22 desktop run had 175 `unit_identity_unresolved` stops.
Offline re-reading found exact unit names and movement values in 80 final
screenshots, including 17 with zero moves. Ninety panels were entirely blank.
These are post-recovery frames, not labelled original failure states; the
current OCR dictionary can also differ from the frozen worker dictionary.
None of these counts is an identification accuracy measurement.

## Changes

The controller reacquires the panel after interface/empire actions and brackets
the blink burst with fresh memory reads and a final screen. It rejects changed
panels, map pans/fades, and changed own rosters/city data before planning an
order. Stacked-unit icon OCR below the unit text is excluded from the selection
signature. A short missing/ambiguous blink gets one additional six-frame sample.
Equal animation scores no longer select an arbitrary tile.

Zero-move selections receive at most three selection-advance attempts for the
same panel/marker before a separate `exhausted_selection_stalled` stop. Unstable
acquisition is bounded at 15 seconds (`unit_selection_unstable`). Existing safe
stack separation and post-movement confirmation remain available.

Before recovery input, unresolved matches save a native-resolution burst,
panel readings, frame timing, marker scores, candidate rejection reasons,
anchor scores, own unit records, city records, and raw own-unit slot bytes.
Memory-before records permit comparison with the final snapshot. Bundles live
in the episode's `diagnostics/identity-*` folders, capped at eight per episode.
These stay local and are not added to uploader payloads.

## Offline benchmark

Run `python tools/identity_benchmark.py`. The benchmark exercises saved-map
perturbations (known blink, missing blink, equal animations, pan), selection
changes, memory changes, exhausted selection, stack matching, and evidence
preservation. The historical 175 screenshots are listed as evidence coverage,
not labelled successful/failed identifications. Static screenshots cannot
reconstruct the original blink burst or exact selected unit.

## Selected-unit memory index investigation

The existing `gamestate.LAYOUT`, decoder and local selection code have no
validated active-unit index. Unit slots are known, but knowing the roster does
not establish which slot the UI selected. No speculative pointer is used.
The next research step is to correlate read-only game-memory samples with
explicitly selected, independently verified units across different IDs,
stacks, turns and civilizations, then validate on held-out selections. This
requires a bounded live investigation; old screenshots cannot establish it.

## Limits

These changes improve acquisition checks and make failures reproducible. They
do not prove a lower live failure rate or resolve visually identical stacks
without additional evidence. Do not infer a live success rate from benchmark
passes. No overnight batch is started by this work. Older V18 packages contain
the earlier controller. The new desktop candidate is `dist-unit-selection/Civ
Auto Player.exe`; its portable worker package and hashes are recorded in
`build/unit-selection-candidate.json`. The attacking launcher candidate alias
now selects this build on its next explicitly requested launch. Nothing is
deployed to the server.
