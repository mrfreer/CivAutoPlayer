# The desktop is now the detailed archive

Updated October 20, 2026.

The public website at https://167.99.233.125 explains the project and displays
compact aggregate results. The private controls and per-run summaries remain at
https://167.99.233.125/dashboard. Full observations and diagnostics belong on the
desktop, where they can be reviewed and used in future model experiments.

## Files on this computer

- `telemetry/server-archive/episodes/`: downloaded server games. Each run has its
  original metadata, events, summary, diagnostics, and copied attempt logs.
- `telemetry/server-archive/packages/`: verified compressed copies of those games.
- `telemetry/server-archive/database/collector-full-20261020.sqlite`: the full
  historical website database restored locally: 399 runs and 620,334 events.
- `telemetry/server-archive/database/before-local-archive-20261020.jsonl.gz`:
  the consistent transfer archive and its logical verification receipt.
- `telemetry/server-archive/database/historical/`: the previous server snapshots.
- `telemetry/backups/collector-before-compression-20261020.sqlite.gz`: the earlier
  verified backup, also retained locally.

The first download copied all 30 completed server episodes, including roughly
50 MB of raw files. An actively running game remains on the server until it
finishes. Existing desktop episode folders and models have not been moved.
SQLite event payloads may be compressed; read them with
`telemetry_server.event_json`. Original episode events.jsonl files are ordinary
JSON Lines and are easier to inspect or feed into the existing analysis tools.

## Automatic downloads

The archive downloader checks the server every five minutes while this computer
is awake. It was started during this transition. The website now has a
**Download server games to this computer** button near the top and on the private
dashboard. Click it to request an immediate check or start the downloader after
a reboot. Allow the browser's open-application prompt if shown.
`Start Server Archive.cmd` also starts it; `Stop Server Archive.cmd` stops it.
It does not launch games or change Windows sleep settings. When the desktop is
off or asleep, server recordings stay queued for a later successful download.

The website button uses the locally registered `civautoplayer-archive` URL
handler, installed for this Windows user. Its fixed action does not interpret
URI parameters or accept website-supplied commands or paths. The browser cannot
confirm download completion; check the local log for results. Other computers
need their own configured downloader and the local installer
`Install Archive Button.ps1` before the button can work there.

Downloads use the existing SSH key on this computer. The exporter exposes no
public raw-data endpoint and excludes game binaries and credentials. Every
archive and extracted member is hash-verified before acknowledging receipt.
Only after the website has the final summary and the local copy is verified
does the server remove the copied raw episode data. Metadata and final summaries
remain on the server for its own worker's status display. Interrupted transfers
retain server records and can retry.

Logs: `telemetry/server-archive/download.log` and `download-error.log`.
Downloader process receipt: `telemetry/server-archive/process.json`.

## What the website stores

The summary database retains run metadata, final metrics/outcomes, latest compact
progress, and verified matching-start fingerprints. It does not accumulate full
turn-by-turn observations or input logs. Existing worker credentials and private
on/off controls continue to work. Older frozen workers can still report through
the legacy endpoint; the server reduces those requests to summaries. Updated
workers discover summary mode and send only compact progress and results.

The private Windows download was rebuilt for this flow. It retains detailed
recordings on the computer that plays each game. The server's already-running
Wine process may continue sending older-format requests until its normal session
restart, but the collector retains only summaries from them. Its game was not
restarted during this change.

The public summary is deliberately not a personality ranking: map differences,
technical failures and incomplete runs still limit conclusions. More recordings
do not automatically train a model.

The remaining October 19–20 overnight desktop batch remains local-only, including
its summaries, at the user's explicit request. Local-only markers protect that
batch and this archive from accidental re-upload. No overnight backlog upload
was started.

## Verification

The complete logical snapshot matched after local restore, including all worker,
run, event and enrollment records. The small website copy preserves the same
399 displayed runs and their comparison evidence. Telemetry and archive tests
cover old/new clients, local-only markers, unsafe archive paths, corrupted
downloads, changed server files, summary-only storage and immutable final results.
The initial summary database was 1,703,936 bytes, versus 307,933,184 bytes for the
full server database. New summaries may increase its size gradually.

Archived databases contain private diagnostic data and hashed account credentials.
They are local records, not files to publish with the website or worker ZIP.
