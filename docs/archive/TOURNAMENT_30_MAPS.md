# Thirty-map profile comparison

Historical protocol: BERZERKER was retired on November 19, 2026. The stopped seven-profile batch and its results remain unchanged. Do not resume its BERZERKER jobs. Future source schedules contain six active profiles (180 games on 30 maps); a rebuilt, validated executable is required to pass the source audit after this profile retirement.

This batch compares the seven existing bot profiles on 30 newly generated Prince starts: 210 scored games, plus two 10-turn pilots. Each scored game runs for 150 elapsed native turns or confirmed defeat. The user authorized up to 60 hours of gameplay with two concurrent workers. Preparation is separate and the launch coordinator waits at most two hours for preparation and resources.

All starts are frozen before scoring begins. Each must have zero Roman cities, an initial Settler, and a distinct map hash absent from previous profile tournaments. When Save is unavailable at turn zero, one empty turn is permitted only after verifying unchanged Settler positions. Each profile receives identical save/map files and the same bot seed within each map. Profile order rotates between maps. No strategies are tuned during the batch.

The existing executable is reused after its source audit and package checksum checks. Runner changes passed 47 focused tests. This is not a newly built gameplay executable or a claim that a fresh full regression suite was run.

The primary measure is mean city-turns, calculated only on maps with valid results for all seven profiles. Reports retain individual outcomes, survival, checkpoints, research milestones, disorder, and capture evidence. Technical failures are excluded explicitly, never counted as defeats or silently retried. All unplayed jobs remain in the frozen plan for a subsequent continuation if the cap or watchdog stops the batch.

`games.csv` provides per-game outcomes. `paired-vs-standard.json` records per-map score differences, wins/ties/losses, and descriptive 95% paired-bootstrap intervals (2,000 resamples, fixed seed). Intervals are exploratory and not adjusted for multiple comparisons. Interpret the full frozen batch, rather than stopping when interim results look favorable. This measures 150-turn empire development, not eventual full-game victory, and the starts are naturally generated rather than stratified by terrain.

Each game has a 90-minute wall limit and five-minute progress watchdog. The runner requires 3 GiB of available commit and 4 GiB of disk at launch; it stops at the existing 512 MiB commit or 2 GiB disk reserve. The pilots must pass with matching verified starts before scored games begin. Results remain local.

Preparation progress: `build/profile-tournament-30-queue.json` and `build/tournament-30-start-preparation.log`.

After launch, `build/profile-tournament-latest.json` points to the frozen plan, live report, and individual evidence under `comparisons`.

Run **Stop Profile Tournament.ps1** to cancel a queued launch and request an active tournament stop. During map preparation, cancellation prevents gameplay from launching; the already-running map generator may finish saving its starts. Keep Windows running and signed in; the coordinator and controller request that Windows stay awake.
