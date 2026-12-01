# Server game viewing — October 27, 2026

The user explicitly authorized displaying the server bot on the public site. This is an exception for current server-game screenshots only; desktop data/export restrictions are unchanged.

Public page: https://167.99.233.125/watch. The project homepage and dashboard link to Watch Live. Viewing needs no dashboard token and cannot issue game input or start/stop commands. Pause affects the visitor's refresh loop only.

`/opt/civ-wine/live_capture.py` runs under `civ-live-view.service`. It locates the current worker's Xvfb process by cgroup, enters that worker's private mount namespace, identifies the DOSBox window by title, and invokes `xwd -id` for that window only. It does not capture the virtual desktop root. A bounded standard-library XWD decoder creates PNG without adding image libraries to the small Droplet.

Only `/run/civ-live/latest.png` and `status.json` are replaced atomically every three seconds. Runtime files disappear on reboot and are regenerated. No persistent frame history, game restart, database migration, desktop capture, remote-control API or new public port was added. Root is used for the mount-namespace operation; the helper has no listener or arbitrary command input. Memory is capped at 64 MB, CPU at 15%, with low scheduling priority.

`live_view.py` supplies public status and image responses. Status filters progress to phase, reported turns and year. It excludes file paths, session IDs and credentials. Missing, unavailable, future-dated or more-than-20-second-old frames are unavailable; stale image requests return 503. Images have no-store and nosniff headers. The page pauses network activity when hidden, supports pause/resume, and explains that worker progress can trail the picture. The viewer is a three-second image feed, not smooth video.

Validation: 26 tests passed (`test_live_view`, existing telemetry and archive-button tests), including PNG decoding, stale/future/offline behavior, bounded metadata/image sizes, public HTTP image responses, and preserved admin authentication. Live HTTPS returned 200 for `/watch` and the PNG, and 401 for unauthenticated worker controls. All three services were active. The worker MainPID stayed 286378 across deployment. Initial capture-service memory was approximately 10 MB and the live PNG approximately 28 KB. A downloaded game-only preview was visually inspected. Browser automation could not initialize on this computer, so interactive browser behavior was not automatically exercised.

Deployment sources were compared with the existing remote files before activation. An unrelated desktop-only personality schema difference was deliberately excluded from the staged server update. The deployment saved originals and its receipt under `/opt/civcollector/before-live-view-20261027T181300Z`. Local stage and manifest: `build/live-view-stage`; prior website sources: `build/live-view-remote-baseline`.

Inspect:

```sh
systemctl status civ-live-view civcollector civ-wine-worker
journalctl -u civ-live-view -n 30 --no-pager
curl -fsS http://127.0.0.1:8765/api/v1/live
```

To disable future capturing without stopping the bot: `systemctl disable --now civ-live-view`. The page then reports waiting once the previous frame becomes stale. Restoring the previous website files from the backup requires restarting `civcollector` only, not the game worker.


The refresh interval was subsequently changed to three seconds at the user's request, in both capture and browser polling. Six existing live-view tests passed again. Previous files are backed up under /opt/civcollector/before-live-3s-20261027T181616Z. Initial five-second capture averaged approximately 6% of one CPU core; the service retains its 15% CPU cap and 64 MB memory cap. Images still replace one latest frame.


The homepage now features the same three-second feed directly under a short introduction, with pause/resume and an Open Watch Live link. Project explanations, results and the existing archive-download button remain below. Only telemetry_project.html changed on the server; no service restarted and no additional capture process was added. HTML IDs and JavaScript syntax were checked. Previous homepage: /opt/civcollector/telemetry_project.before-live-homepage-20261027T181930Z.html. Public HTTPS validation confirmed the live viewer precedes the project details and the feed remained available.
