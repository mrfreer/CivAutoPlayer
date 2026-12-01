# Repaired-run unknown screen audit

October 17, 2026, approximately 10 p.m. local. Audit of the ten recorded
`unknown_fullscreen` stops in `parallel-test-20261017-181538`.
The running workers were not modified or restarted.

| Family | Count | Workers / attempts |
|---|---:|---|
| Modern-era leader greeting/narration | 5 | 11/6, 12/1, 4/5, 5/5, 8/1 |
| World council / multi-leader conversation | 2 | 3/1, 6/6 |
| Black-background spaceship announcement | 1 | 12/4 |
| Visibly garbled frames | 2 | 6/3, 7/4 |

## Reproduced cause

Correction during implementation: initial measurements accidentally smoothed
the 640x400 diagnostic screenshots. Native nearest-neighbor replay shows all
five pass paper density (921–1005 matches) and enclosing rules. They fail the
decorated-rail check: modern panels use four colors rather than the required
eight. The fix requires at least four colors plus at least 100 vertical color
edges in each rail, preserving the paper and enclosing-rule requirements.
Real modern frames have 522–526 edges per rail.

The two council screens share a different multi-portrait layout. One offers
an exchange of knowledge after discovery of Democracy; the other shows a
friendship greeting. They need their own layout recognition and verified
interaction handling. Treating them as a generic dismissible notice would
skip a decision in at least one case.

The spaceship frame reads `Zulus build space ship.` It is an announcement;
the saved frame alone does not establish a defeat or victory. Recognition
and acknowledgement must preserve that distinction.

The two garbled captures contain dense multicolor noise, unlike an ordinary
palette fade. Their logs stop after normal map activity. These files do not
establish whether the source is DOSBox rendering, capture, or another fault;
they do not prove RAM pressure is the cause. Diagnose separately from OCR.

## Follow-up priority

1. Patterned-panel diplomacy detection with negative replay tests.
2. Council layout and choice verification.
3. Exact spaceship-announcement handling, without outcome inference.
4. Capture/render diagnostics for the two garbled frames.

Evidence: `build/latest-unknown-paths.json` lists all original screenshots;
`build/latest-unknown-montage.png` provides a visual index.

## Implementation

`dist-late-screens/Civ Auto Player.exe` replaces the rail palette-size
assumption with spatial edge evidence. A rival spaceship announcement is
acknowledged only with its specific text and an otherwise black page; it is
not labelled defeat. Council and garbled frames remain unknown.

All 174 automated tests pass (`build/late-screens-tests.log`). The ten
screens are retained as regression fixtures, including the four that must
remain unknown. The expanded packaged replay has 322 cases, including all
312 prior cases; results are recorded in `build/late-screens-packaged.json`.
Rollout script: `build/Apply Late Screen Update.ps1`. It stops only the old
twelve-worker batch, preserves all its files, and launches twelve replacement
workers with the earliest original deadline (approximately 6:15 a.m. October
18). It does not extend the run by another twelve hours. Interrupted attempts
are deliberate stops and must be excluded from technical failure comparisons.
