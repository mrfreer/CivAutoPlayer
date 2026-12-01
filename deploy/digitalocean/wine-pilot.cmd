@echo off
cd /d Z:\var\lib\civwine\CivAutoPlayer
"Civ Worker.exe" --check < NUL > Z:\var\lib\civwine\check.log 2>&1
if errorlevel 1 exit /b 1
"Civ Worker.exe" --internal-batch --output Z:\var\lib\civwine\trial-wine11-foreground --base-config Z:\var\lib\civwine\CivAutoPlayer\dosbox-base.conf --game-dir Z:\var\lib\civwine\CivAutoPlayer\game --bot "Z:\var\lib\civwine\CivAutoPlayer\Civ Auto Player.exe" --dosbox Z:\var\lib\civwine\CivAutoPlayer\dosbox\DOSBox.exe --games 1 --max-attempts 1 --turns 10 --max-seconds 420 --max-hours 0.13 --stall-seconds 300 --bot-profile balanced --split eval < NUL > Z:\var\lib\civwine\trial-wine11-foreground.log 2>&1
if errorlevel 1 exit /b 1
"Civ Worker.exe" --internal-upload --url https://167.99.233.125 --credential Z:\var\lib\civwine\worker-credential.json --root Z:\var\lib\civwine\trial-wine11-foreground --state Z:\var\lib\civwine\upload-state.json < NUL > Z:\var\lib\civwine\upload.log 2>&1
exit /b %errorlevel%
