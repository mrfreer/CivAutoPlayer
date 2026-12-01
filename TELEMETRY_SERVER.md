# Bot data collector — local pilot

The collector stores raw event records, episode metadata, final summaries and computer heartbeats in SQLite. No game files, screenshots, credentials, or arbitrary filesystem attachments are uploaded. Event records may contain local diagnostic path strings already recorded by the bot. Local episode files remain the durable upload queue. This is telemetry only: the server cannot issue shell commands, update bots, launch games or retrain models.

## Run

Use the installed Python 3.13 runtime. No third-party packages are required. Run commands from the CivAutoPlayer folder.

For this computer, `Start Data Server.ps1` provisions credentials once and starts both processes hidden, collecting the three current experiment groups. `Stop Data Server.ps1` stops only those data-service processes. The bot tests continue independently.

```powershell
python telemetry_server.py add-worker dashboard --admin --credential telemetry/dashboard-credential.json
python telemetry_server.py add-worker david-desktop --credential telemetry/desktop-credential.json
python telemetry_server.py serve --port 8765
```

The default database is `telemetry/collector.sqlite`. Open http://127.0.0.1:8765 and paste only the `token` value from the dashboard credential file. The dashboard keeps it in page memory; reloading requires reconnecting. Worker credentials cannot read the dashboard or other computers' results. The unauthenticated `/health` endpoint exposes only service availability.

```powershell
python telemetry_uploader.py --credential telemetry/desktop-credential.json --root batches/parallel-test-20261018-184340 --root batches/parallel-test-20261018-184404 --root batches/parallel-test-20261018-184432 --watch
```

Omit `--watch` for one sync. The uploader checks every 60 seconds, uploads existing records before newer records, and saves acknowledged byte offsets to `telemetry/upload-state.json`. Use a separate `--state` file per uploader/server combination and only one uploader per state file. If offsets are lost, replay is safe: duplicates are accepted only when identical. Partial final lines wait until the bot finishes writing. A final summary is accepted only after `run_finished` arrives. Unfinished/crashed runs retain raw records and appear as collecting; a heartbeat reports their supervisor status separately. No final result is invented for a crashed recorder.

## Storage and access

- `workers`: hashed bearer credentials, roles, revocation and last contact.
- `runs`: strategy, code fingerprint, train/eval split, metadata and final summary.
- `events`: full append-only JSON records keyed by computer, run ID and sequence.
- Raw events retain observations/decisions needed for future ML analysis. Uploading does not add evaluation data to training or approve any model deployment.
- `GET /api/v1/dashboard`: admin credential; structured workers and runs.
- `POST /api/v1/ingest`: worker credential; bounded metadata/event chunks and optional final summary.
- `POST /api/v1/heartbeat`: worker credential; bounded status only.
- `GET /api/v1/package`: admin credential; fixed private Windows ZIP download when published.
- `POST /api/v1/enrollment`: admin credential; creates a unique computer's setup code, valid 15 minutes.
- `POST /api/v1/enroll`: single-use setup code; issues a worker-only credential. No shared credential is embedded in downloads.
- Revoke with `python telemetry_server.py revoke david-desktop`. Issue a new worker ID/credential for replacement. A revoked uploader retains local records and reports upload errors.

Do not share credential files or copy the admin credential to remote workers. Files contain plaintext tokens; protect the telemetry directory using the machine's account permissions. Database entries contain only token hashes. Back up SQLite using its backup API or stop the server before copying the database; a live WAL database must not be backed up by copying only the main file.

## Experiment interpretation

The dashboard separates personalities, train/eval splits and code fingerprints. It displays final records separately from ongoing uploads, distinguishes confirmed defeats from technical failures and truncations, and does not invent wins or a composite success score. Mean turns and peak cities are descriptive; independent maps and incomplete long-running games can bias apparent leaders. Live campaign events are retained but the comparison totals reflect finalized summaries only.

## Remote computers: next deployment step

This first version deliberately binds only to loopback and runs as a hidden local process, not a Windows service. It does not yet have a public URL, startup-on-reboot behavior, TLS certificates, external hosting or retention limits. For a remote pilot, host it behind an HTTPS reverse proxy with request limits and timeouts, provision one worker credential per computer, and give each uploader that HTTPS URL. Remote plaintext HTTP and credential-bearing redirects are rejected by the uploader. Do not expose Python's development HTTP listener directly to the internet. Keep raw recordings locally until server backups and restore have been verified.

Testing: `python -m unittest test_telemetry`. HTTP tests require permission to open localhost sockets in the sandbox. They cover authentication, authorization, revocation, retry idempotency, ordering, atomic rollback, chunking, partial writes, delayed summaries, and upload limits.
