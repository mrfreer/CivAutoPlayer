# Saved-start comparisons

The first experiment is an A/A smoke check: one frozen Balanced executable,
three saved positions, two isolated replicas per position, ten completed turns
per replica. It validates the comparison machinery; it cannot rank strategies.
Existing positions are not claimed to be newly generated or independent maps.

`paired_comparison.py prepare` copies each SVE plus its MAP companion into a
new experiment folder and records both hashes. Duplicate positions, missing
MAP files and existing output folders are rejected. The plan pairs bot seeds
and counterbalances replica order (AB, BA, AB). Seeds govern bot tie-breaking,
not all randomness inside Civilization.

`paired_comparison.py run` freezes the plan, executable and game asset hashes.
Every replica gets a fresh game directory containing only the selected save
in slot zero. Its writable OCR glyphs start from the same frozen template in
a separate LOCALAPPDATA directory, preventing one replica's learned letters
from changing the next replica's recognizer. The glyph hash is recorded.
The loader requires the drive prompt, then one occupied,
highlighted slot and nine empty slots. It never falls back to a new game.
Before the bot takes policy actions it records a hash of decoded initial state.
Both replicas need identical initial hashes before the pair is considered
matched. The player civilization is read from the selected save's label and
resolved against the decoded civilization table, so a save with no active unit
still records empire metrics. Missing initial or final metrics cannot produce
a comparable pair. Technical failures, missing verification and mismatches are excluded
from comparable results. An interrupted job is preserved rather than silently
rerun; changing frozen inputs requires a new experiment directory.

Results are `jobs/<start>-<replica>/result.json`, normal episode recordings and
`comparison-report.json`. Uploads preserve experiment, starting-position and
replica labels. The dashboard has a Saved-start comparisons table showing
initial-state checks and results. A turn horizon is not a victory.

The Droplet uses its existing single Wine worker and resource limits. A pending
comparison runs before ordinary games, streams records every 30 seconds and
then yields to continuous play through systemd's existing restart. The dashboard
OFF control stops either mode; OFF remains persistent. Failures pause the
comparison for inspection and then ordinary games can resume. Server reboots
do not silently replace interrupted comparison jobs with fresh trials.

The package now supports A/A or matched profile A/B comparisons. Choose baseline
and candidate profiles (including science) in the comparison launcher, or use
--compare-profile-a balanced --compare-profile-b science. Both replicas use the
same frozen executable, assets, starts and seed, but select different profiles.
A whole-profile comparison changes several behaviors and is not a single-rule
causal experiment. The active earlier A/A run remains frozen. Longer
horizons and more starts are required for conclusions about playing strength.

## Desktop execution

The current six-job experiment has moved to
`comparisons/paired-aa-desktop-verified-20261019`. `desktop_comparison.py` runs it
sequentially with window-targeted background input/capture and a separate
`david-desktop-paired` upload identity. It leaves the existing twelve desktop
workers alone. OCR, saves, emulator binary, configuration and bot identity are
frozen; each replica has its own writable game and OCR directories.

`Stop Desktop Comparison.cmd` requests a graceful stop for this experiment
only. Logs, upload offsets and results stay in the comparison directory. The
website ON/OFF button continues to control the remote server, which has
returned to ordinary always-on games. The preliminary server jobs remain
recorded separately and must not be combined with this desktop experiment.

Example preparation (from the workspace):

```powershell
python paired_comparison.py prepare --output build/my-aa-check --save C:/games/CIVIL0.SVE --save C:/games/CIVIL2.SVE --save C:/games/CIVIL3.SVE --turns 10
```

Use the corresponding MAP files with the same stems beside each source SVE.
Execution accepts `run --output ... --bot ... --dosbox ... --base-config ...
--game-dir ...`. A frozen `Civ Worker.exe` exposes the same runner through
`--internal-paired`. Keep bot profiles and model settings unchanged for A/A.
