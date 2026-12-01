#!/usr/bin/env bash
set -euo pipefail
export WINEPREFIX=/var/lib/civwine/prefix
export WINEARCH=win64
export WINEDLLOVERRIDES='mscoree,mshtml='
export WINEDEBUG='fixme-all'
cd /var/lib/civwine/CivAutoPlayer
timeout 240s wineboot --init > /var/lib/civwine/boot.log 2>&1
wine cmd /c ver > /var/lib/civwine/version.log 2>&1
timeout 600s wine cmd /c 'Z:\var\lib\civwine\wine-pilot.cmd' > /var/lib/civwine/console.log 2>&1
echo 'Wine pilot commands completed; inspect result.json and upload.log for gameplay evidence.'
