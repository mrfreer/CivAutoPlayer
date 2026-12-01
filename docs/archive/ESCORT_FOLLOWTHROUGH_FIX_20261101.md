# Escort activation follow-through

The unchanged-policy probe reserved Phalanx 20 in London but never activated it. Both runs logged two London campaign visits without a verified activation. `open_campaign_roster` permanently excluded a city after two visits, even if no roster click had occurred. Separately, `open_city` assumed the requested city occupied screen tile (7,6); the recorded failed London frame actually places London at (4,1), with Birmingham at (7,6).

## Change

- Campaign city visits now resolve a unique map translation using at least two visible city anchors, all decoded city positions and the requirement that the requested city be in view. Ambiguous translations fail closed. A unit may obscure the requested city's sprite. After clicking, the existing roster-title check must still confirm the requested city before activation.
- Other city visitors retain their existing centered-click path; the alignment fallback is available if the center is not a city.
- Campaign roster visits use the existing bounded backoff schedule (3, then 6, 12, up to 24 turns for unchanged unresolved membership), instead of permanent exclusion after two visits. Changed membership permits a fresh attempt. Within-turn repeats remain blocked.
- A new `campaign_roster_visit` event records requested members and whether the city visit was verified. An unsuccessful unit activation click still retains its original protection against repeated uncertain clicks.
- Home-guard requirements, diplomacy, production priorities, troop quotas and campaign launch thresholds are unchanged.

## Validation and limits

732 full regression tests passed with localhost access. After the final viewport disambiguation adjustment, 51 focused tests passed. The recorded London frame resolves to (4,1), including when tested against the full archived decoded city list. Synthetic checks cover wrapping, insufficient anchors and ambiguous alignments. A separate frozen executable is built under `dist-escort-followthrough` and checked against source before launch.

The next live probe repeats the same qualifying saved position twice for 20 native turns, serially, with unchanged Army Aggressive strategy. Each game has a 15-minute cap and five-minute native-progress watchdog. This is a controller-fix diagnostic against historical unchanged-policy replays, not proof of strategic superiority. Home-base deterioration and repeated rally changes remain separate issues.

Session location: `build/escort-followthrough-probe-latest.json`. Original saves, stable package and server remain unchanged. Records stay local.
