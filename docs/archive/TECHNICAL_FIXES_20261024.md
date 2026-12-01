# Technical recovery changes — October 24, 2026

The 12-worker experiment remains stopped. This update changes bot UI handling and
identity recovery, not military strategy or machine-learning models.

## Purchases

The native game has two distinct Buy dialogs. Affordable purchases show a price,
treasury and Yes/No choices. Unaffordable purchases show only price and treasury
in a shorter dialog. The latter was incorrectly reported as unreadable.

The parser now recognizes that shorter dialog without inventing confirmation
choices. The bot can cancel it and try the next cheaper defender. In a disposable
native save with ten gold, it rejected a 31-gold Phalanx and bought a four-gold
Militia, verifying the debit to six gold and the production-shield increase.
With zero gold it rejected both options and preserved the strongest defender build.
These are engineered mechanism checks, not strategy-performance results.

Genuinely unreadable menus/quotes now save a screenshot and back off for 2, 4, 8,
16 and then 20 turns rather than retrying every turn. A successfully read quote
clears that failure history. Affordability decisions still use the displayed quote.

## Small map popups

All three saved idle failures were real closed, stippled gray notices: citizen
Temple demands in Rome and Carthage, and a Mongol civil-war notice. The old search
looked for long flat gray runs and missed these stippled interiors. The detector
now probes gray interiors across the map and still requires a closed black frame
and verified gray dialog body. All three saved screens route to the popup handler;
the ocean negative fixture still remains a map.

## Unit selection

The saved unstable-selection cases included a science menu appearing during a
capture burst, and an exhausted Phalanx advancing to a Cavalry. Such transitions
now return to the UI dispatcher or reacquire the stable new selection without
sending an order from the stale panel. Their elapsed UI-transition time no longer
counts as a continuously broken unit selection.

A missing blink can now be resolved only after panel, memory selector, roster and
viewport stability checks, using at least two visible city anchors that all match
exactly one world offset. Missing selectors, conflicting rosters and ambiguous
anchor arrangements still refuse orders. Diagnostic bundles now retain the memory
selection signature and selected slot for future replay. The previous failed
bundles did not retain these selector bytes, so they cannot prove that this fallback
would have resolved the old missing-blink case.

## Spaceship announcements

The old handler could exhaust two Space attempts before delayed input became
ready. It now sends one Space, observes, and if the exact recognized announcement
remains after four seconds, tries one Enter. It sends no further acknowledgements
and stops after twelve seconds if the page remains. A verified return to the map
resets this encounter. Timing and bounded retries pass tests; a natural live
spaceship encounter has not yet validated this change.

## Validation and remaining issue

- 479 regression tests passed.
- The frozen executable passed 20/20 screenshot checks, including all three new notices.
- Native purchase fallback and no-funds handling were verified in isolated saves.
- Package version: `20261024T211236Z`.
- Brief native smoke-test evidence is in `build/technical-recovery-smoke-latest.json`.

Civilization's observed R6003 integer-divide-by-zero crash remains unresolved.
The second exited game showed only a DOS prompt, so its cause is unknown. Neither
is honestly counted as fixed by these bot changes. Reproducing the engine crash
needs a separate targeted investigation. No game binary or process memory was
patched; the native purchase fixtures changed only copied-save treasury values.

This package is local only. No deployment, uploads, model training or restart of
the twelve-worker batch was performed.
