# Science-first server simulation

The website's live game uses the pure-vision controller and science strategy from
`38c4bb4`, packaged from `civ_eval/pilot.py`. The old Balanced executable and its
historical records remain separate. The read-only RAM evaluator measures progress;
its observations are never inputs to the gameplay controller.

Build on Windows using `build-science.ps1 -Python <python.exe> -GameAssets <game-folder>`.
This requires PyInstaller, NumPy and Pillow. The build includes OCR/quiz assets and
the scene artwork, but uses the existing private server game and DOSBox installation.
Run the full root tests, `tests/test_science_deployment.py`, and `tests/server`.
Check `CivScience.exe --check` on Windows and under the server's Wine runtime.

The executable directory is `/var/lib/civwine/science-player`; the supervisor is
`/opt/civ-wine/science_runner.py`. Install `science-worker.conf` as a drop-in at
`/etc/systemd/system/civ-wine-worker.service.d/science.conf`. Existing dashboard
ON/OFF controls still manage the same service and STOP marker. The live capture
service still captures only its DOSBox window, every three seconds.

Each attempt starts a fresh Roman Chieftain game with the science-first player,
20,000 DOSBox cycles, a 1,000-turn limit and a 12-hour watchdog. The supervisor
waits 30 seconds after completion/failure, and pauses new attempts below 192 MiB
free disk. It honors STOP and SIGTERM, with forced Wine cleanup after 75 seconds
if graceful shutdown fails. The onedir build avoids repeated extraction caches.
During a game, free space below 64 MiB also requests a graceful stop. The viewer
explains low-disk pauses instead of showing an unexplained missing picture.

Install `99civ-cache-clean` in `/etc/apt/apt.conf.d/` to remove downloaded `.deb`
installer caches after package installation; this leaves installed packages and
all game records intact. The December 12 recovery reclaimed 231 MiB with
`apt-get clean` after unattended upgrades refilled the cache. The first corrected
science run had reached turn 196 before later maintenance interrupted it.

Progress and results go to `/var/lib/civwine/science-sessions`. `report.json` retains
the existing bounded live-view status contract. Detailed results are not uploaded
as legacy telemetry or relabeled as historical Balanced games. The homepage says
explicitly that the activity table contains historical uploads.

Before activation, back up the website sources, capture/control scripts and service
configuration. Deploy only after checksum verification. Roll back by stopping the
worker, removing the science drop-in, restoring the backed-up website/capture/control
files, reloading systemd and restarting the original worker and website services.
Do not delete sessions, credentials, game assets or collector data during rollback.
