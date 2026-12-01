"""Local-only, bounded desktop attacking-policy soak test."""
import argparse
import ctypes
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent


class Memory(ctypes.Structure):
    _fields_ = [('length',ctypes.c_ulong),('load',ctypes.c_ulong)] + [
        (name,ctypes.c_ulonglong) for name in
        ('total_phys','avail_phys','total_page','avail_page','total_virtual','avail_virtual','extended')]


def free_commit():
    memory=Memory();memory.length=ctypes.sizeof(memory)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory)):
        raise OSError('Cannot measure memory headroom')
    return memory.avail_page


def save(path, value):
    temporary=path.with_name(path.name+f'.{os.getpid()}.tmp')
    temporary.write_text(json.dumps(value, indent=2), encoding='utf-8')
    temporary.replace(path)


def control(folder):
    session = json.loads((folder / 'session.json').read_text())
    session['pid'] = os.getpid()
    def persist():
        save(folder / 'session.json', session)
        for name in ('attacking-12hour-session.json','desktop-12hour-session.json'):
            pointer=ROOT/'build'/name
            if pointer.exists() and json.loads(pointer.read_text()).get('output')==str(folder):
                save(pointer,session)
    deadline = datetime.fromisoformat(session['expected_stop']).timestamp()
    processes = []
    try:
        for index, worker in enumerate(session['worker_directories'], 1):
            if time.time() >= deadline or (folder / 'STOP').exists():
                break
            if free_commit() < 512 * 1024**2 or shutil.disk_usage(ROOT).free < 2 * 1024**3:
                session['stop_reason']='resource_reserve'
                break
            worker = Path(worker)
            command = [sys.executable, str(ROOT / 'batch.py'), '--output', str(worker / 'trials'),
                       '--games', '10000', '--max-attempts', '10000', '--turns', '0',
                       '--max-hours', str(max(.001, (deadline-time.time())/3600)),
                       '--max-seconds', '43200', '--stall-seconds', '600',
                       '--continue-on-failure', '--failure-cooldown', '60', '--keep-awake',
                       '--split', 'eval', '--seed', str(20000 + index*10000),
                       '--difficulty', session['difficulty'],
                       '--bot-profile', session['profiles'][index-1], '--background-window',
                       '--bot', session['bot'], '--dosbox', session['dosbox'],
                       '--base-config', session['base_config'], '--game-dir', str(worker / 'game')]
            with (worker / 'supervisor.log').open('w') as log:
                environment = dict(os.environ)
                # These rules-based workers do no parallel numerical training.
                # Avoid a BLAS thread pool (and its stacks) in every bot.
                environment.update(OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1',
                                   MKL_NUM_THREADS='1', NUMEXPR_NUM_THREADS='1')
                environment['LOCALAPPDATA']=str(worker/'appdata')
                process = subprocess.Popen(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                                           env=environment, creationflags=subprocess.CREATE_NO_WINDOW)
            processes.append(process)
            session['worker_pids'].append(process.pid)
            persist()
            time.sleep(8)
        session['phase'] = 'running'
        persist()
        while any(p.poll() is None for p in processes):
            reason = None
            if (folder / 'STOP').exists():
                reason = 'user_stop'
            elif time.time() >= deadline:
                reason = 'time_limit'
            elif shutil.disk_usage(ROOT).free < 2 * 1024**3:
                reason = 'disk_reserve'
            elif free_commit() < 512 * 1024**2:
                reason = 'memory_reserve'
            if reason:
                session['stop_reason'] = reason
                for worker in session['worker_directories']:
                    (Path(worker) / 'trials' / 'STOP').touch()
                break
            time.sleep(5)
        for process in processes:
            process.wait()
    finally:
        for worker in session['worker_directories']:
            (Path(worker) / 'trials' / 'STOP').touch()
        for process in processes:
            if process.poll() is None:
                process.wait()
        session['phase'] = 'finished'
        session['finished'] = datetime.now(timezone.utc).isoformat()
        session['worker_exit_codes'] = [p.poll() for p in processes]
        persist()


def launch(until=None,profiles=None,workers=12,hours=12):
    if not 1<=workers<=12 or hours<=0:
        raise SystemExit('Choose 1–12 workers and a positive duration')
    fix=ROOT/'build/roster-followthrough-candidate.json'
    if not fix.exists():fix=ROOT/'build/irrigation-recovery-candidate.json'
    if not fix.exists():fix=ROOT/'build/unit-readiness-candidate.json'
    if not fix.exists():fix=ROOT/'build/emissary-progress-candidate.json'
    release = json.loads((fix if fix.exists() else ROOT/'build/all-profiles-offense-candidate.json').read_text())
    package = Path(release['folder'])
    bot = package / 'Civ Auto Player.exe'
    if hashlib.sha256(bot.read_bytes()).hexdigest() != release['bot_sha256']:
        raise SystemExit('Bot checksum does not match the validated attacking build')
    manifest=json.loads((package/'package-manifest.json').read_text())
    for name,expected in manifest['sha256'].items():
        if hashlib.sha256((package/name).read_bytes()).hexdigest()!=expected:
            raise SystemExit('Package file changed: '+name)
    selected_profiles=profiles or (['army-aggressive','builder','balanced','science']*3)[:workers]
    if len(selected_profiles)!=workers or any(p not in manifest['profiles'] for p in selected_profiles):
        raise SystemExit('Choose one supported profile per worker')
    if shutil.disk_usage(ROOT).free < 4 * 1024**3:
        raise SystemExit('Less than 4 GiB free; batch not launched')
    if free_commit() < 3 * 1024**3:
        raise SystemExit('Less than 3 GiB commit headroom; batch not launched')
    latest = ROOT / 'build/attacking-12hour-session.json'
    if latest.exists():
        previous = json.loads(latest.read_text())
        state = json.loads((Path(previous['output']) / 'session.json').read_text())
        if state['phase'] != 'finished':
            raise SystemExit('An attacking run is already recorded as active; inspect it first')
    now = datetime.now(timezone.utc)
    deadline=datetime.fromisoformat(until) if until else now+timedelta(hours=hours)
    if deadline.tzinfo is None or deadline<=now:
        raise SystemExit('Stop time must be a future timestamp with a timezone')
    folder = ROOT / 'batches' / (f'attacking-{hours:g}hour-' + now.strftime('%Y%m%dT%H%M%SZ'))
    folder.mkdir(parents=True)
    (folder / 'TELEMETRY_LOCAL_ONLY').write_text('Local evaluation; do not upload.\n', encoding='utf-8')
    worker_directories = []
    for index in range(1, workers+1):
        worker = folder / f'worker-{index:02d}'
        worker.mkdir()
        shutil.copytree(package / 'game', worker / 'game')
        if any((worker/'game').glob('*.SVE')) or any((worker/'game').glob('*.MAP')):
            raise SystemExit('Fresh-game worker unexpectedly contains a saved game')
        glyphs=worker/'appdata/CivAutoPlayer/glyphs.json';glyphs.parent.mkdir(parents=True)
        shutil.copyfile(package/'comparison-glyphs.json',glyphs)
        (worker / 'trials').mkdir()
        worker_directories.append(str(worker))
    session = dict(output=str(folder), started=now.isoformat(),
                   expected_stop=deadline.isoformat(),
                   expected_stop_local=deadline.astimezone().isoformat(),
                   hours=(deadline-now).total_seconds()/3600, workers=workers, profiles=selected_profiles,
                   policy=release['policy'], bot=str(bot), bot_sha256=release['bot_sha256'],
                   dosbox=str(package / 'dosbox/DOSBox.exe'),
                   base_config=str(package / 'dosbox-base.conf'), worker_directories=worker_directories,
                   worker_pids=[], phase='starting', local_only=True, split='eval', turn_limit=None,
                   difficulty='prince',start_kind='new_game_requested',restart_on_defeat=True,restart_on_technical_failure=True,
                   controller=release.get('controller'),route_memory=release.get('route_memory'),
                   scene_recovery=release.get('scene_recovery'),surprise_policy=release.get('surprise_policy'),
                   capture_defense=release.get('capture_defense'),
                   exploration=release.get('exploration'),
                   glyph_isolation='private_per_worker',package_version=release['version'],
                   note='Independent fresh maps; operational soak, not a matched comparison. '
                        'City founding and attack orders are not confirmed captures.')
    for key in ('bot', 'dosbox', 'base_config'):
        if not Path(session[key]).is_file():
            raise SystemExit(f'Missing {key}')
    save(folder / 'session.json', session)
    evidence=folder/'controller-sources';evidence.mkdir()
    for name in ('launch_attacking_12hour.py','batch.py'):
        shutil.copyfile(ROOT/name,evidence/name)
    with (folder / 'controller.log').open('w') as log:
        process = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), '--control', str(folder)],
                                   cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                                   creationflags=subprocess.CREATE_NO_WINDOW)
    session['pid'] = process.pid
    save(latest, session)
    save(ROOT / 'build/desktop-12hour-session.json', session)
    print(json.dumps(session, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--control', type=Path)
    parser.add_argument('--until',help='Preserve an existing run deadline when applying an updated policy')
    parser.add_argument('--workers',type=int,default=12)
    parser.add_argument('--hours',type=float,default=12)
    parser.add_argument('--profiles',nargs='+',help='Explicit profile for each worker')
    args = parser.parse_args()
    control(args.control) if args.control else launch(args.until,args.profiles,args.workers,args.hours)
