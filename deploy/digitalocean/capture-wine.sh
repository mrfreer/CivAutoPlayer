#!/usr/bin/env bash
set -euo pipefail
pid=$(systemctl show civ-wine-pilot -p MainPID --value)
if [ "$pid" -le 1 ]; then echo 'Pilot is not running'; exit 1; fi
nsenter --mount="/proc/$pid/ns/mnt" -- /bin/sh -c '
for auth in /tmp/xvfb-run.*/Xauthority; do
    if [ -f "$auth" ]; then export XAUTHORITY="$auth"; break; fi
done
DISPLAY=:99 xwd -root -silent -out /var/lib/civwine/screen.xwd
'
