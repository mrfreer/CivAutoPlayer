# Wine pilot — October 18, 2026 (America/New_York)

The Windows bot successfully played a bounded ten-turn evaluation on the existing Ubuntu Droplet, using Wine 11 and a virtual X display. This proves a short compatibility run, not full-game reliability, overnight operation, or multi-worker capacity.

## Verified result

- Server: `167.99.233.125`, Ubuntu 24.04, one shared CPU, 512 MB nominal RAM.
- Worker identity: `wine-pilot-01`, a distinct worker-only credential.
- Run ID: `20261019T000847_58255d6a` (UTC identifier; the local date was October 18).
- Profile/split: Balanced / evaluation.
- Result: `survived_horizon`, ten completed turns, not a victory.
- Two cities: Rome and Caesarea; final population two, two technologies, two units.
- Setup, game-window capture, input, memory decoding, research, settlement movement and founding all executed.
- The packaged Windows uploader sent 54 events over HTTPS with zero reported upload errors.
- The authenticated central dashboard contains this exact worker/run ID and its final summary.
- Batch attempt duration: 177.81 seconds, including startup and initial game-option configuration.
- Whole pilot unit: about 3 minutes 11 seconds, 92.173 CPU seconds, 160.6 MiB peak memory and 221.7 MiB peak swap, per systemd accounting.

Local evidence: `build/wine-pilot/result.json`, `bot.log`, and `upload.log`. The result contains the full saved summary. Diagnostic virtual-display images are in `build/wine-pilot-screen.png`; that screenshot was taken during an earlier setup attempt, not at the completed game's final turn.

## Required compatibility choices

Ubuntu's original Wine 9 could initialize the prefix but the bot hit an unimplemented `ucrtbase.dll.crealf` function. Official WineHQ stable 11.0 resolved that runtime blocker.

Direct systemd/Linux stream inheritance caused the packaged Python runtime to fail with `init_sys_streams` / invalid handle. Running from a Windows `.cmd` file with explicit `< NUL` and Windows-side output redirection resolved it. A Wine-console attempt did not resolve it.

Background-window mode did not reliably complete new-game setup. A screenshot confirmed rendering and progression as far as the leader-name prompt, but the automation did not finish setup. Foreground capture/input inside the private virtual desktop successfully completed setup and gameplay. The Windows package's normal launcher still defaults to background mode; use the dedicated Wine wrapper for this Linux pilot.

A 120-second stall watchdog was too short during initial setup. The successful run allowed 300 seconds for stalls, 420 seconds per attempt, a ten-turn horizon, and a separate 15-minute service lifetime ceiling.

## Isolation and final state

- Dedicated unprivileged `civwine` account and `/var/lib/civwine` prefix/data; it cannot read the collector's database or administrator credential.
- Private Xvfb desktop, no public VNC/RDP/display port.
- Service limited to 50% CPU, `MemoryHigh=160M`, `MemoryMax=224M`, swap at most 768M, and 128 tasks.
- One worker at a time. Collector and Nginx remained active and passed HTTPS health checks during and after the experiment.
- Temporary 1 GiB swap was created for the pilot and safely removed afterward. It was never added to fstab.
- The pilot is finished and its service is inactive; no Wine processes remain. No automatic Wine games are enabled at boot. Existing Windows workers were not changed.
- Wine 11, Xvfb, runtime files, logs, and scripts remain installed for follow-up. Final disk headroom was about 2.8 GiB. Do not assume a restart has sufficient memory without recreating swap or increasing RAM.

Remote scripts: `/opt/civ-wine/wine-pilot.sh`, `/var/lib/civwine/wine-pilot.cmd`, and `/etc/systemd/system/civ-wine-pilot.service`. Local source copies are under `deploy/digitalocean/`. The `.cmd` file names the successful output folder explicitly; select a new folder before any rerun, or the resumable supervisor will see an already completed trial rather than start another game.

## Next experiment

Run one longer evaluation with fresh output paths, temporary swap, the same resource protections, and foreground mode. Check sustained progress and collector responsiveness. The significant swap use on this small machine argues against treating it as a twelve-worker game host. Any capacity increase needs measurement; no Droplet resize or additional paid resource was created.
