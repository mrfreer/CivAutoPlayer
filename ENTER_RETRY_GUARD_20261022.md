# Shared Enter retry protection

The failed budget-pilot game recorded 361 Enter inputs during observed turn 2.
Earlier limits covered individual menus but not every controller path. The
exact original stuck screen was not retained, and the old input log did not
name the sending handler. A bounded replay reproduced the problem: the
generic `handle_popup` handler was confirming an ordinary map because a
purple ocean band satisfied the old long-non-black-line popup heuristic.

## Root cause repaired

The reproduced ocean band at native row 167 spanned more than 100 pixels in
colour `(85, 73, 162)`. There was no dialog, and the panel clearly showed a
Babylonian veteran Phalanx with one move remaining. Popup recognition now
requires a closed black frame with a gray interior. Neutral straight rules
only propose dialog locations; they are not sufficient evidence by themselves.
Known title-interior probes also recognise nested left-side Options menus and
narrow government menus, which can leave the map/end-turn text visible behind
them. Both the actual ocean and Options captures are regression fixtures.

## Protection

Every Enter sent through `Bot.press` now shares one confirmation guard. A third
Enter for the same semantic UI context is blocked while own game state remains
unchanged. Changing handlers, missing a memory read, map water animation,
portrait animation, and unknown graphics do not grant new retries. Revisiting
an old context retains its attempts until a verified own-state change occurs.

Known dialogs are distinguished by their actual menu/title/text. Observed
startup option checkbox changes are genuine UI changes, so disabling five
options is supported. Own-state progress includes year, economy, technology,
city state, and unit positions/moves/orders. Unit type-byte hiding while city
rosters open and the selection bit are excluded from the memory fingerprint.

On a blocked third attempt, the controller saves `*_enter_stalled.png`, its
JSON context/source record, and recent frames, emits `input_retry_stalled`,
then stops with `enter_stalled` before sending another key. Input events also
record the calling function and source line. Unsent focus failures do not
consume the two-attempt budget.

External stop requests now also save the current screen and recent frames,
covering watchdog exits that previously retained only loading screenshots.
Capture/storage failures do not authorize more confirmation input. Startup
before `Bot` exists retains its separate bounded, verified loader.

## Verification and scope

The unit suite covers animation, unknown graphics, alternating handlers and
dialogs, missing memory, legitimate state changes, option toggles, source
logging, evidence capture and focus loss. The full regression suite passed
418 tests; the frozen executable passed 16 labelled screen checks,
including both newly captured cases.

A separate two-job, five-turn smoke test uses the saved starting position that
previously stalled. It is diagnostic only and is not pooled with the valid
older budget-policy pair. Live outcomes are recorded under the directory
referenced by `build/enter-guard-smoke-session.json`. The new candidate is
`dist-confirmation-guard/Civ Auto Player.exe`. No remote deployment or upload
is part of this change. Both smoke games completed five turns with matching
initial states, passing the former turn-2 failure. The six-game budget pilot
is restarted separately with fresh matched pairs on the immutable verified
worker package; earlier results remain separate.

## Follow-up: Find City overlay

The next pilot stopped on turn 17 because two legitimate Find City confirmations
had been classified as end-turn input. The white input dialog leaves the map's
end-turn text visible behind it and does not match the gray list-dialog detector.
Version `semantic_enter_guard_v2` recognizes its exact title and closed black
border, then uses the entered city name as its context. End-turn confirmations
retain their separate two-attempt limit. Repeating the same Find City input
without progress is still bounded. The actual overlay is retained in
`tests/fixtures/enter_guard_find_city.png`.

All 420 regression tests and 16 frozen-executable screen checks passed. The
completed start-01 pair is preserved. Both sides of start-02 and start-03 are
run separately on the corrected executable; no A/B pair mixes builds.
