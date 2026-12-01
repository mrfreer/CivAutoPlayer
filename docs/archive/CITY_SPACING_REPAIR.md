# City spacing repair

Minimum center-to-center distance is now five map tiles, including diagonals
and east-west wrapping, against every known city regardless of ownership.
Sites prefer distances of five to six tiles from the nearest friendly city.
Five tiles leaves the city work areas separate. Existing cities are retained.

The source previously had two bypasses: a missing active-unit marker caused
an unconditional B key, and a screen-only fallback could found based on
visible cities without knowing about cities beyond the viewport. Both are
removed. Every settler B key now passes a fresh world-state check immediately
before input. Unknown positions or missing state withhold founding. The
unique initial settler can still found the capital without a visible marker.
Ambiguous ties when identifying active settlers no longer select the first
candidate. Site reservations already use the shared minimum-distance rule.

Validation: 184 passing automated tests (`build/city-spacing-tests.log`),
including diagonal/wrapped/foreign-city spacing, the final founding check,
missing-state behavior, missing-marker behavior, and ambiguous settlers.
Build: `dist-city-spacing/Civ Auto Player.exe`.
