# Twelve-hour desktop attacking test

Policy: `all_profiles_offense_v15`. All 346 regression tests and seven frozen screen-recognition cases passed. The executable and worker package passed checksum/manifest verification.

Every personality can now conduct bounded land campaigns. Builder, balanced and science bots begin optional campaigns after reaching three cities, nine combined population, 30 gold and no disorder; they attack existing wartime enemies and barbarians. Their active campaigns can request attackers before optional research and infrastructure. Their primary economic/research identities remain.

Army-aggressive has no campaign economy gate, researches Bronze Working then Mathematics and The Wheel before returning to its normal research plan, and prepares one mobile attacker even before discovering a city target. The opening attacker requires a current home defender, no nearby threat or disorder, and enough support capacity left for a founder. An actual campaign still requires a reachable, explored hostile city, a viable army and home guards. Existing peace treaties remain protected.

The desktop run starts October 21, 2026 at 11:29 a.m. EDT and is scheduled to end at 11:29 p.m. EDT. Twelve workers run independent new maps: three army-aggressive, three builder, three balanced and three science. Games have no turn horizon, restart after defeats/technical stops, and share a twelve-hour wall deadline. Idle sleep is inhibited while batch workers live. Closing the lid can still suspend Windows.

Results: `batches/attacking-12hour-20261021T152910Z`. Each worker keeps isolated game files and detailed evaluation records. No uploader is launched, and a `TELEMETRY_LOCAL_ONLY` marker prevents later automatic telemetry exports. Stop with `Stop Desktop 12 Hour.cmd`. The controller also requests shutdown if disk free space drops below 2 GiB or commit headroom below 512 MiB.

The first startup (`20261021T152304Z`) was stopped during capacity checks because each bot created 24 threads and used about 770 MiB of private memory. The restarted run limits BLAS/OpenMP numerical pools to one thread per worker, reducing observed private memory to about 28 MiB per bot. No model training runs in this test. A second preflight (`20261021T152514Z`) exposed the empire planner overriding aggressive research with Monarchy. V15 prevents that override; a live-menu regression verifies Mathematics wins over Monarchy. Both preflights stopped cleanly; keep them separate from the twelve-hour results.

This is an operational soak test on independent maps, not a controlled comparison proving which personality is better. Count attack orders, observed enemy-city ownership changes, secured cities, defeats and technical failures separately. Artificial staged captures from earlier tests are excluded. These evaluation records are excluded from training exports.

Startup verified at about 11:32 a.m.: all twelve workers playing, twelve supervisors and twelve DOSBox processes alive, all personalities recording V15. Workers had advanced 10–75 turns, with about 6.1 GiB of commit headroom. See the run folder's `startup-verification.json`. Actual captures remain to be measured.
