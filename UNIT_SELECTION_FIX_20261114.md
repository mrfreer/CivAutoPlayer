# Unit selection without visible cities

Scope: priority 1, the two `unit_selection_unstable` endings in the November 11 capital-growth experiment. No strategy or readiness-timeout policy changed.

Both terminal bundles report `memory_selection_needs_map_anchor`. Map 1 selects Roman Militia slot 1; map 2 selects Roman Militia slot 0. Both have two eligible Militia at different world positions, no visible city anchors, and a clear marker at screen tile (7, 6), with top animation score 450. The native displayed/cursor selectors agree. Earlier retry logs mention missing markers, but that is not the terminal cause in these captures.

The previous controller filters to the selected slot, then rejects it because the pre-filter roster has multiple locations and no city anchor. The fix records evidence only after the capture passes panel, viewport and memory stability checks and has a visible marker plus a readable native selector. The no-city resolver accepts that evidence only if the current memory signature, panel and marker position still match. Existing civilization, home, movement and activity checks still apply. Evidence is cleared at each new acquisition.

The two original terminal bundles are preserved as regression fixtures in `tests/fixtures/selection_no_city`. Tests replay the actual frames and raw snapshots through `read_unit_selection` and `active_map_pos`: removing the new evidence reproduces the old rejection; supplying it resolves the recorded slot. Negative cases cover static frames, changing memory and a different screen position.

Validation: 50 focused selection tests passed, including a repeat with the project's Python 3.13 runtime. Full discovery in the default runtime ran 768 entries: 745 passed, 22 local HTTP checks hit sandbox socket restrictions, and one module could not import PyInstaller. The operation-probe module subsequently passed all six tests in Python 3.13. After inspecting the HTTP tests' loopback-only destinations and synthetic temporary data, a narrowly scoped rerun was approved; all 32 tests in live-view, summary-storage and telemetry passed. No persistent failure remains in these checks, but this was not one unrestricted full-suite pass. Logs: `build/selection-no-city-full-tests.log`, `build/selection-no-city-focused-tests.log`, and `build/selection-no-city-local-http-tests.log`.

The replay verifies identity resolution, not subsequent live gameplay. No executable was rebuilt or promoted, and no long-game comparison was launched.
