"""Run the packaged vision player under Wine with bounded games and disk use.

Uses the existing worker service, STOP marker and live-view report contract.
Game reports stay in science-sessions; historical telemetry is never relabeled.
"""
import json
import shutil
import signal
import subprocess
import time
from pathlib import Path

BASE = Path('/var/lib/civwine')
PLAYER = BASE / 'science-player' / 'CivScience.exe'


def win(path):
    return 'Z:' + str(path).replace('/', '\\')


def save(path, value):
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value))
    temporary.replace(path)


def main():
    stopping = False

    def stop(*_):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    root = BASE / 'science-sessions'
    root.mkdir(exist_ok=True)
    while not stopping and not (BASE / 'STOP').exists():
        if shutil.disk_usage(BASE).free < 192 * 1024 * 1024:
            save(BASE / 'report.json', {'progress': {'phase': 'paused: low disk space'}, 'profile': 'science'})
            time.sleep(30)
            continue
        session = root / time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())
        session.mkdir()
        progress_file = session / 'progress.json'
        stop_file = session / 'STOP'
        command = ['wine', str(PLAYER), '--package-dir', win(BASE / 'CivAutoPlayer'),
                   '--output-dir', win(session), '--status-file', win(progress_file),
                   '--stop-file', win(stop_file), '--foreground', '--difficulty', 'chieftain',
                   '--cycles', '20000', '--turns', '1000', '--max-seconds', '43200']
        save(BASE / 'report.json', {'profile': 'science', 'progress': {'phase': 'starting science-first game'}})
        with (session / 'worker.log').open('wb') as log:
            process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
            started = time.monotonic()
            stop_since = None
            progress = {'phase': 'starting science-first game'}
            while process.poll() is None:
                now = time.monotonic()
                if (stopping or (BASE / 'STOP').exists() or now - started > 43200
                        or shutil.disk_usage(BASE).free < 64 * 1024 * 1024):
                    stop_file.touch(exist_ok=True)
                    stop_since = stop_since or now
                    if now - stop_since > 75:
                        process.terminate()
                        try:
                            process.wait(timeout=10)
                        except subprocess.TimeoutExpired:
                            process.kill()
                        subprocess.run(['wineserver', '-k'], timeout=15)
                        break
                try:
                    progress = json.loads(progress_file.read_text())
                except (OSError, ValueError):
                    pass
                save(BASE / 'report.json', {'profile': 'science', 'progress': progress,
                                          'last_update': time.time(), 'output': str(session)})
                time.sleep(3)
        final_path = session / 'vision-pilot-latest.json'
        try:
            final = json.loads(final_path.read_text())
        except (OSError, ValueError):
            final = {'stop_reason': 'worker_failed', 'exit_code': process.poll()}
        save(session / 'result.json', final)
        summary = {key: final[key] for key in ('stop_reason', 'outcome', 'elapsed_native_turns',
                                              'spaceship_launched') if key in final}
        save(BASE / 'report.json', {'profile': 'science', 'progress': {'phase': final['stop_reason']},
                                  'last_update': time.time(), 'result': summary, 'output': str(session)})
        # Allow terminal results to be seen and avoid rapid startup failure loops.
        for _ in range(30):
            if stopping or (BASE / 'STOP').exists():
                return
            time.sleep(1)


if __name__ == '__main__':
    main()
