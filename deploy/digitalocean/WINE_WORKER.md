# Remote Wine worker

The current deployment uses the [science-first player](SCIENCE_WORKER.md).
The Balanced worker described below is retained as the historical rollback path.

The authenticated dashboard has a Droplet worker ON/OFF button. ON starts one
Balanced bot continuously, automatically starting fresh games after defeat
or a technical failure. Repeated ON while active leaves it running. OFF
requests graceful shutdown and result upload, with a 90-second cleanup fallback.
The separate Windows workers are unaffected.

The collector's admin-only `/api/v1/remote-worker` endpoint accepts GET status
or POST `{"enabled":true}` / `{"enabled":false}`. It talks to a local Unix socket
accessible only to the collector account and root. The controller accepts only
three fixed commands and manages only `civ-wine-worker.service`; clients cannot
choose shell commands, file paths, profiles or arbitrary service names.

Components are in `/opt/civ-wine`, with sessions under
`/var/lib/civwine/sessions`. The worker uses the existing limited ingestion
credential and uploads every 30 seconds, retaining records and upload offsets
for retries. The website shows finalized records in its existing results tables.
Interrupted games and technical failures are not wins. No model training occurs.

The worker has 224 MiB RAM, 768 MiB swap and 50% CPU limits. The collector has
separate limits. A 1 GiB swap file supports this small Droplet. Only the control
and worker services start at boot. A persistent STOP marker preserves OFF across
reboots; ON clears it. Systemd restarts exited or crashed workers after 30 seconds.
The internal batch rolls over daily (or after 1,000 attempts), with a fresh
recording folder and no overall runtime cutoff. Each individual game retains
its 12-hour safety watchdog and 10-minute progress watchdog so a stuck game
cannot consume the worker forever. These limits restart games, not the service.

Inspect with `systemctl status civ-wine-worker` and
`journalctl -u civ-wine-worker`. The previous ten-turn pilot remains a separate
record. Continuous operation remains an experiment, not a proven reliability claim.
