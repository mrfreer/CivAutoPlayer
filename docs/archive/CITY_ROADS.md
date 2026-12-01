# Early roads between cities

The subsequent early-expansion build reserves a founder until the fourth city
and changes shared early production priorities; see EARLY_EXPANSION.md. The
historical road-only release and frozen experiments described below keep their
original behavior.

New normal games use `--city-roads early` by default, across all personalities. `--city-roads off` retains the previous worker schedule. Batch launches accept the same switch. Existing games and frozen comparison executables keep their original behavior.

Between two and five cities, at most one spare Settler works on city links ahead of ordinary irrigation/mining jobs. Until the third city, an expansion Settler is retained when there is room to found; existing city-site assignments are preserved. Normal defense and garrison choices are unchanged. After the early link is complete, the Settler can resume ordinary jobs or settlement.

The planner connects nearby cities (at most twelve geometric tiles apart), prefers existing roads and short gaps, and limits candidate paths to twenty steps. City centers act as network endpoints. The first implementation builds new road tiles on grassland, plains and desert, reusing the worker's existing supported road terrain. Existing roads on other land can participate. Water crossings and new road construction on unsupported terrain are left unplanned. Completed connections do not trigger shortcut-building.

Foreign cities and armed foreign units have a two-tile avoidance buffer. Both construction targets and movement toward them use those blocks. Existing treaty/movement blocks, rejected-road jobs, and other workers' reserved squares are respected. The memory-based observation mode remains diagnostic rather than fog-of-war safe.

Telemetry includes road assignments, observed completed road tiles, physical connected city-pair counts, total pairs and components. Existing reinforcement journeys now record departures and arrivals, with elapsed game turns for completed weak-city reinforcement trips. These events do not change military decisions. Physical connectivity does not guarantee a safe reinforcement journey; compare actual arrivals and city losses as well.

Validation includes map wrapping, gaps, completed links, detours, occupied/blocked routes, unsupported terrain, preserving founders and assigned sites, limiting road crews, routing safety and reinforcement timing. The frozen executable retains the recent technical screen repairs.

A two-job, ten-additional-turn A/B pilot checks saved loading and matching initial states. The subsequent main plan has twelve jobs: two historical saved positions, three A/B repeats each, one background game at a time, and a one-hundred-additional-turn horizon. A is Balanced with the road priority off; B is otherwise the same Balanced bot with it early. The first saved map has an unconnected two-city pair with four missing road tiles. The second already has its pair connected and supplies a sanity case plus later expansion. This is a small historical-map pilot, not a representative random-map benchmark. A missing treatment trigger is inconclusive.

The prior second-city experiment remains retained: its first A game recorded defeat at turn 81 and its first B failed at startup. That pair is not comparable and ten jobs remain pending. Its failing capture was the Civilization title screen; the new common loader recognizes that exact title-art silhouette and applies bounded intro handling, waits for the named load menu or drive prompt, and gives no generic key to an unknown screen. Both sides of the new road trial use that same loader.

Paths: comparisons/early-roads-smoke-20261019 and comparisons/early-roads-20261019. Reports include road assignments, completed road tiles, first observed physical connection, growth checkpoints and completed reinforcement travel times. A connection already present in the initial save is recorded at the first observation and must not be credited to a policy. No favorable gameplay outcome is claimed before results exist.

Published on October 19, 2026: Windows package 20261019T214009Z (SHA256 c0bfbf3ddab2f9fd08c37125c239349039bcca1bfdfc3dd5cbfbd2cb718927ce). Bot SHA256 02f7d5583b44b686c0514eeaeeb4b4ef323226116269aeb03b912d3b891638d9. The same bot is installed for future server games and in dist-maintenance for new desktop runs. Existing games and older frozen comparisons retain their builds. The regular Autoplay launcher now uses the maintenance build and a fresh output directory; its Stop script follows the recorded session.

261 offline regression tests passed. The frozen bot passed the seven-screen audit; the rebuilt worker passed its native package manifest check. ZIP hashes, CRC and credential exclusion were verified. The public endpoint rejected an anonymous download, and its authenticated ZIP matched the published SHA256 and size.

Both ten-turn pilot replicas completed with identical initial-state fingerprints. Neither had available Settlers to exercise the new road assignment during that short window, so the pilot validates loading and instrumentation, not policy effectiveness. The twelve-job main experiment (paired-67f82872afa9) has started, with records visible on the dashboard. It remains in progress and no strategic winner is known. New records include physical road connectivity and actual completed reinforcement-trip timings; a future result must distinguish preexisting connections, growth and triggered road work.
