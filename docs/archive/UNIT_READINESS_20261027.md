# Bounded unit readiness

The selector trace captured foreign or out-of-range selectors while the panel
was blank or showed an exhausted unit. Full blink bursts then rejected those
transitioning scenes. The readiness gate now runs before full unit identification.

It reads the current panel and selected-unit decoder. A readable own unit,
including an exhausted unit with a verified own selector, proceeds through the
existing full identification and bounded selection-advance rules. A blank or
conflicting panel, unreadable selector or missing memory causes no-input refresh
passes of at most 1.2 seconds, polling every 150 ms. Each poll synchronizes the
native clock with exact-horizon enforcement, then recaptures the screen. Dialogs,
end-of-turn screens, native-turn changes and stop requests yield to the normal
top-level handlers. A native-turn change never authorizes an order from an old
plan. Pending readiness never invokes unit selection recovery or a Wait key.

An unchanged readiness transition is bounded across passes by 30 seconds, then
stops with a diagnostic screenshot and unit_readiness_timeout. Recognized scene
or native-turn progress resets that deadline. Existing selection, memory-layout,
Enter and input guards remain in force. The gate does not guess IDs, change
movement rules or shorten global key/menu timings.

The gate is enabled in the new source and candidate executable. Experimental
identity/viewport reuse remains off in ordinary games. The explicit
unit_readiness comparison rule can disable the gate in its control arm only.

Validation: all 639 regression tests passed. Focused cases cover readable own
and exhausted units, unavailable selectors, bounded pending passes, dialog and
end-turn handoff, stops, native-turn changes, exact-horizon exceptions, total
timeout across calls and suppression of full bursts/recovery keys while pending.

The functional live replay uses the same later-game saved position and bot seed
10001 from the selector trace, three exact native ticks, normal input timing,
full identification and no experimental reuse. It verifies live wait coverage,
no keypresses inside waits, exact turn stopping and absence of control failures.
This single arm cannot establish a speedup or long-run reliability.

Candidate: dist-unit-readiness/Civ Auto Player.exe.
Live result: build/unit-readiness-replay-latest.json.
The live replay passed: three waits, zero keypresses inside waits, zero recorded
control failures and an exact three-turn stop. Two waits resumed when a readable
own unit appeared; one yielded on a native-turn change. Experimental identity
reuse remained off. This validates the handling of those transitions, not a
measured speed benefit or endurance reliability.

Local package version 20261028T025931Z passed the frozen-source, ZIP, manifest
and packaged-worker integrity checks. build/unit-readiness-candidate.json is
the new local candidate receipt. Start Autoplay.ps1, launch_attacking_12hour.py
and launch_fresh_two_cities.py now prefer that package, with the prior emissary
package retained as fallback. The package also includes the already implemented
early_four_cities_v2 source policy. Experimental timing, identity reuse and
learned defense remain off in ordinary games. Historical candidate receipts
remain intact. All game records remain local; the remote server is unchanged.
