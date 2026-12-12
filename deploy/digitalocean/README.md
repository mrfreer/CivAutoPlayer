# Deployed collector: 167.99.233.125

Current simulation: [science-first, pure-vision Chieftain player](SCIENCE_WORKER.md),
shown on the homepage and `/watch`. The original worker package and historical
telemetry remain available separately.

Ubuntu 24.04, one 512 MB / 10 GB Droplet. It hosts the project summary website and one always-on Wine game worker. The desktop is the main detailed-data archive.

The earlier bounded Wine pilot was replaced by `civ-wine-worker.service`. Both the collector and worker are active. Public project information is at `/`; authenticated controls and game summaries remain at `/dashboard`.

- Public dashboard/API: `https://167.99.233.125`
- Public server-game viewer: `https://167.99.233.125/watch`. `civ-live-view.service` captures only the DOSBox window every three seconds; `/run/civ-live` retains one PNG and a small public status file. No desktop frames or screenshot archive are uploaded. See `LIVE_VIEW.md`.
- Application source: `/opt/civcollector/telemetry_server.py` and dashboard HTML.
- Data: `/var/lib/civcollector/collector.sqlite` (SQLite WAL).
- Runtime: unprivileged `civcollector` system account, bound to `127.0.0.1:8765`.
- Public entry point: Nginx on 80/443, HTTPS redirect, 2 MiB request limit, connection/rate limits, proxy timeouts. UFW allows SSH and HTTP/HTTPS.
- TLS: Let's Encrypt IP certificate via Certbot 5.4+, short-lived profile, checked twice daily by `civ-certbot-renew.timer`. Deploy hook reloads Nginx. No purchased domain required.
- App restart at boot/on failure: `civcollector.service`.
- Daily consistent backups: `civcollector-backup.timer`, under `/var/backups/civcollector`; two dated compressed logical snapshots retained, each checksum-verified. The October 20 update streams these without a full temporary SQLite copy. Restore with `telemetry_storage.restore_archive` into a new database. Same-Droplet backups are supplemented by the user-approved local copy of the pre-compression database; original Windows recordings are also retained.
- Storage safety: ingestion returns HTTP 507 once database plus WAL exceeds approximately 1 GiB or free disk falls below 512 MiB. The uploader retains local files and retries. This intentionally prevents filling the small Droplet; increase capacity or archive data before the limit is reached. Backups skip when insufficient disk reserve remains.
- Collection mode: `TELEMETRY_SUMMARIES_ONLY=1` retains compact progress, results and verified-start evidence. The full historical collector was restored and verified locally before replacement with a roughly 1.6 MiB summary database. Legacy uploads are reduced to summaries; new Windows workers send compact summaries directly.
- Detailed server recordings: SSH-only `/opt/civ-wine/archive_export.py`; the desktop downloader verifies every archive and extracted file before acknowledging raw-file removal. Final summaries and metadata remain on the server. See `LOCAL_ARCHIVE.md` for locations and start/stop controls.
- Memory: collector limited to 160 MiB by systemd. The dashboard is a pilot, not yet designed for millions of finalized games.

The initial database migration uses Python's SQLite backup API, preserving existing worker/admin credential hashes and recorded game data. Credentials themselves are not printed or placed in a web directory. Existing dashboard/desktop credential files on Windows remain valid. The user explicitly authorized uploading existing and future game telemetry; game binaries, screenshots, and SSH private keys are excluded.

October 20 storage update: ingestion supports bounded gzip requests and stores event payloads losslessly compressed. Historical TEXT payloads remain readable; new payloads may be BLOBs. Use `telemetry_server.event_json` or `telemetry_server.connect` when querying event JSON. See `TELEMETRY_STORAGE_20261020.md` for migration verification and measurements. Future installers must stage `telemetry_storage.py` along with the server and backup script.

Authorization exception: the remaining October 19–20 overnight desktop batch backlog must stay local at the user's explicit request. Do not resume its uploader without new authorization; previously uploaded records remain on the server.

## Windows uploader

`Start Remote Upload.ps1` switches only the uploader, using a separate `telemetry/upload-remote-state.json`. Replays against the seeded database are idempotent. Existing game workers are not restarted. `Start Data Server.ps1` remembers the remote upload URL on subsequent manual starts. The local collector remains an archive of data received before the switch; its dashboard is not the live remote view.

## Maintenance

SSH uses `root@167.99.233.125` and the user's designated local SSH key. Never share its contents.

```sh
systemctl status civcollector nginx
journalctl -u civcollector -n 50 --no-pager
systemctl list-timers civcollector-backup.timer civ-certbot-renew.timer
systemctl start civcollector-backup.service
/opt/certbot/bin/certbot renew --dry-run
df -h /
du -sh /var/lib/civcollector /var/backups/civcollector
```

To add another computer, generate a distinct credential on the server and securely copy only that credential to the worker:

```sh
sudo -u civcollector python3 /opt/civcollector/telemetry_server.py --database /var/lib/civcollector/collector.sqlite add-worker office-pc-01 --credential /var/lib/civcollector/office-pc-01.json
```

The credential file should be mode 600. Use the uploader with `--url https://167.99.233.125`, the assigned credential, recording roots and a unique state file. Revocation uses the same CLI `revoke office-pc-01`. This server does not issue remote shell commands.

## Private Windows package

The dashboard's Download Windows package button calls admin-only `GET /api/v1/package`. The fixed artifact is `/var/lib/civcollector/packages/CivAutoPlayer-Windows.zip`; it is not served publicly by Nginx. It includes the user's game copy, frozen worker and bot executables, DOSBox, dependency notices/source archives and a manifest. It excludes existing saved games, telemetry, SSH keys and all upload/admin credentials.

The dashboard creates a 15-minute, single-use setup code with admin-only `POST /api/v1/enrollment`. A new computer redeems it at `POST /api/v1/enroll` for a distinct worker-only credential; only its hash is stored on the server. Consuming a code and creating the worker are one database transaction. A copied package alone cannot upload or obtain administrator access. New package sessions use evaluation recordings, a selected personality, 1–12 slots (mixed mode requires a multiple of three), and a maximum 12-hour deadline. Run one slot first on each fresh computer. Locked-session gameplay and a complete fresh-machine game remain unverified.

Build with PyInstaller from `worker_agent.py`, then `build_worker_bundle.py`; the latter uses designated game/emulator files and license/source artifacts only. Versioned ZIP path, byte count and SHA-256 are recorded in `build/worker-package-latest.json`. Run the packaged `Civ Worker.exe --check` before publishing. The package is unsigned and portable, not a system installer. Downloading does not itself start games.

Deploy/redeploy source through `install.sh`; review before running. It installs into a dedicated application directory and never replaces an existing collector database. OS prerequisites: `nginx python3-venv ufw`. The script provisions the HTTPS certificate and enables services. Do not copy a live SQLite main file alone; use the backup API or an integrity-checked snapshot.
