# Technical fixes — October 19, 2026 follow-up

## Investigated evidence

The current local snapshot contains 1,433 summarized runs, including 584 classified technical failures. Historical totals: 242 unknown fullscreen, 124 idle recognition failures, 109 government highlight failures, 33 acknowledgement stalls, 32 science highlight failures, 15 fatal errors, 10 production stalls, 8 diplomacy stalls, 5 unknown diplomacy dialogs, 2 window closures, 2 production title failures, and one each startup and production-highlight failure. These combine older code versions and are not a failure rate for the new build.

The most recently started 150 summarized runs contain eight technical failures: four acknowledgement stalls, three unknown fullscreen and one production stall. The acknowledgement stalls are from older desktop executables; the existing announcement guard fix remains included in this release.

## Repairs

1. The five most recent unknown-fullscreen captures are Civilization power graphs. Recognition now requires the fixed report title, gray plotting area and six mostly intact vertical grid rails. Curves may overwrite a small fraction of the rails. The bounded informational-page handler acknowledges this screen without treating it as victory or defeat. Three distinct captures plus title-only/layout-only negative cases cover the rule.
2. Production menus can have the first rows obscured by unit graphics. The title search no longer stops just before the actual city title. Missing unit rows are recovered only inside a verified dialog, on the expected eight-pixel row grid, with a complete ADM suffix and at least four actual letters uniquely matching a unit name. The saved Nicopolis failure now recovers Settlers, Militia and Phalanx at their physical coordinates, reads Phalanx as highlighted, and counts four arrow steps to Temple. Unreadable titles and ambiguous rows retain conservative failure behavior.
3. Production-stall diagnostics now save the exact frame used for the decision.
4. The live collector refused new records with HTTP 507 because disk free space fell below its 512 MiB reserve. Rebuildable APT index caches, hash-verified duplicate deployment files, and old Wine extraction directories unreferenced by process mappings/open files/executables/current directories were removed. Approximately 339.6 MiB was reclaimed. No game records or collector databases were removed. The reserve remains unchanged, and retained uploads resumed.

## Validation and publication

- 252 offline regression tests passed before the final stricter four-letter check; six focused checks passed on final source, including rejection of a misleading one-letter unit prefix and all three real power-graph variants.
- All 13 localhost HTTP collector tests passed.
- The final frozen bot passed a seven-screen offline executable audit.
- Worker ZIP CRC, manifest hashes, required modules, four profiles and credential exclusion passed. The ZIP includes only the three intentional comparison SVE/MAP pairs, not game history or credentials.
- The authenticated website download was streamed and its SHA256 and byte count matched the built package; anonymous access returned HTTP 401. Dashboard JavaScript syntax was checked, and the live page includes Science and rule-comparison labels.

Bot: dist-maintenance/Civ Auto Player.exe
SHA256: 8ff447ec534722075ec518dc50633f0a6f947cfb0fb40f9d95c96edce785a80a
Installed atomically at /var/lib/civwine/CivAutoPlayer/Civ Auto Player.exe for subsequent games. Rollback: /opt/civ-wine/civbot-before-technical-ccba116b8e8b.exe. The active game was not restarted. Both server services were active; the worker restart count remained zero.

Published Windows package: 20261019T210513Z
SHA256: d610ae4008a61ada274d11b76bda3fa2b60c879524ad89eac0cb8d3d4990f7c0
Size: 52,171,455 bytes.

Collector compatibility and dashboard comparison labels were deployed with backups and a health check. Free space after publication was about 715 MiB. This remains a small disk; ongoing telemetry growth will consume headroom. No paid capacity changes were made.

## Limits and ongoing experiment

These are offline reproductions, not measured reductions in live failure rates. The separate small-font production stall is recognizable, but its repeated failure to close has not been explained or repaired. The blank-panel idle capture looks like a map, but its original stop cause remains unresolved; the original capture preceded exact-frame idle diagnostics. Government/science highlight failures include older builds with later focus repairs and are not being claimed solved anew.

The previously authorized twelve-game safe-second-city comparison finally launched when the approval service recovered. Its first one-city saved start was verified, and live records reached turn 51 at the publication check. It uses its own frozen earlier executable, so today's reliability patches do not change the experiment midway and its progress is not proof of those patches. No A/B strategic result is available yet.
