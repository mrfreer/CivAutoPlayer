CIV AUTO PLAYER — WINDOWS WORKER

1. Extract the entire ZIP to a writable folder, such as Documents\CivAutoPlayer.
   Do not run it inside the ZIP or put it under Program Files.
2. On the dashboard at https://167.99.233.125, connect with the owner's dashboard
   token. Under Add a computer, choose a unique name, e.g. office-pc-01, and create
   a setup code. Each code expires after 15 minutes and can be used only once.
3. Double-click Start Workers.cmd. Choose Army Aggressive, Builder, Balanced,
   Science (option 6), Surprise Attack (option 7), or Mixed. Mixed uses the original four
   profiles in equal slots: 4, 8 or 12 workers. Surprise Attack is explicit opt-in. Start with one Balanced
   worker on a new computer; increase only after observing resource use.
4. Choose a run length up to 12 hours. Paste the setup code at the hidden prompt.
   Subsequent sessions on that computer reuse its own local credential.
5. Games restart after defeats or technical failures until the deadline. Results
   upload automatically over HTTPS. This package records evaluation data.

No Python, separate DOSBox installation, SSH key, or administrator access is
required. Windows 10/11, 64-bit, with a signed-in desktop is the intended target.
Keep Windows signed in. Locked/disconnected sessions have not been verified.
The bot still depends on reliable game-window capture and input.

CONTROLLED COMPARISONS
Double-click Run Controlled Comparison.cmd, or choose option 5 in Start Workers.
One background worker plays three packaged saved positions twice each with
the same Balanced bot and seed, for ten turns per run: six games in total.
The default A/A check tests repeatability. Option 5 also accepts different
baseline and candidate profiles, such as balanced and science, for a matched
profile comparison. Ten turns is a smoke check, not proof of playing strength.
Each replica gets separate game files and the same initial OCR dictionary.
Bot, emulator, game assets, configuration and OCR hashes are frozen. Initial
decoded states must match; missing empire measurements invalidate comparisons.
Enrollment and HTTPS uploads work as usual. See Saved-start comparisons on the
dashboard. Local results are in data\comparisons, including comparison-report.json.
Games run sequentially with a 15-minute safety limit per attempt. Technical
failures pause the experiment for review. Stop Workers.cmd stops either mode.
Ordinary workers and comparisons cannot run together in the same package folder.

STOP: press Ctrl+C in the launcher, or double-click Stop Workers.cmd. Allow time
for cleanup and final upload. Closing the console with X may bypass cleanup;
Stop Workers.cmd remains available and every supervisor has its time limit.
Only this extracted folder's game workers are stopped. Do not start a second
session in the same folder. Do not move the folder while it is running.

LOCAL DATA: data\batches contains episode events, summaries, and logs. These files
are the durable upload queue. Network outages retain records for retry. Do not
delete them until backups are verified. data\upload.log and final-upload.log show
upload status. The uploader does not copy game binaries or screenshots to the
server; it sends game observations, decisions, summaries and diagnostic path
strings already in those records.

PRIVATE FILE: data\worker-credential.json identifies this computer. Do not share
it or copy an already-enrolled data folder to another computer. Each computer
must enroll separately. The downloadable ZIP contains no credentials, SSH keys,
or dashboard token. Its only saved games are the three documented comparison
starting positions; personal game history and telemetry are excluded.

PERSONALITIES
Double-click Start Science Bot.cmd for one Science worker, or choose option 6.
Army Aggressive: early attacks against nearby weaker cities, respecting signed peace treaties.
Surprise Attack: Army Aggressive rules plus a seeded 20% chance to authorize attacks
on a peaceful rival with an explored city within six tiles of an offensive unit.
At most one opportunity is rolled every 40 observed turns when eligible; authorization lasts
20 turns. Civilian movement cannot authorize treaty breaking. Choose option 7
or double-click Start Surprise Attack Bot.cmd. It is also available in comparisons
as surprise-attack. Its effect on final results has not been established.
This new profile is currently a local release. Remote telemetry acceptance needs
the matching server update; until then its records remain queued locally.
Builder: settlement and economic development, with emergency defense.
Balanced: building first, escorted campaigns once its economy meets the gate.
Science: research buildings and spaceship technology, with shared defense and no optional campaigns. Automatic spaceship launch is not implemented.
These are experimental rules, not learned gameplay policies. The danger model
remains offline. Finishing at a time/turn limit is not a confirmed victory.

THIRD-PARTY SOFTWARE
DOSBox 0.74-3 is unmodified and distributed under GNU GPL; see dosbox\Documentation
for its original license/notices. Corresponding DOSBox source and SDL/SDL_net
source archives are in third-party-sources, including their license files and
build instructions. The SDL DLLs remain dynamically replaceable.
Official sources: https://www.dosbox.com and https://www.libsdl.org
Civilization is the user's supplied MicroProse game; its copyright and original
documentation remain with their respective owners. This private package is not
a public freeware release or a grant of additional game distribution rights.

TECHNICAL CHECK: "Civ Worker.exe" --check verifies the bundled file hashes without
starting games or contacting the server. The manifest excludes mutable data.
The bot executables are unsigned. This build has not yet been tested end to end
on a fresh second computer; begin with one worker as a pilot.

EARLY CITY ROADS
New normal games prioritize safe road links between nearby cities using one spare Settler. Assigned city sites and an early expansion Settler are retained. This applies to all four personalities. The direct bot CLI accepts --city-roads off for comparisons; the matched road-policy trial runs on the desktop separately. Road connections and reinforcement journey timing are recorded.
DATA STORAGE
The website keeps compact progress and final summaries. Detailed game recordings
remain on the computer that played the game. Server games are archived to the
owner's desktop through a separate private SSH downloader. Desktop workers do
not upload full turn-by-turn records when connected to the summary website.

