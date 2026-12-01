"""Resumable, bounded Civilization trials using dedicated DOSBox processes.

Each trial ends at defeat or the declared turn horizon. Technical failures
are attempts, never wins/losses or completed trials. No model training occurs.
"""
import argparse
import ctypes
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import time
import hashlib
import bot_profiles


class _MemoryStatus(ctypes.Structure):
    _fields_ = [('length', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [
        (name, ctypes.c_ulonglong) for name in (
            'total_phys', 'avail_phys', 'total_page', 'avail_page',
            'total_virtual', 'avail_virtual', 'extended')]


def free_commit():
    memory = _MemoryStatus()
    memory.length = ctypes.sizeof(memory)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory)):
        raise OSError('Cannot measure memory headroom')
    return memory.avail_page


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save(path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, indent=2), encoding='utf-8')
    tmp.replace(path)


def classify(summary, forced=None):
    reason = forced or summary.get('reason', 'missing_summary')
    if (reason == 'defeat' and summary.get('outcome', {}).get('outcome') == 'confirmed_defeat'):
        return 'defeat'
    if reason == 'turn_limit' and summary.get('completed_turns', 0) > 0:
        if summary.get('turn_accounting')=='native_game_turn_counter_v1' and summary.get('horizon_exact') is not True:
            return 'technical_failure'
        return 'horizon'
    if reason == 'user_stop':
        return 'user_stop'
    return 'technical_failure'


def watchdog(status, now, started, last_progress, last_turn, stalled, maximum):
    """Pauses do not trigger a stall timeout; total wall limit still applies."""
    turns = status.get('turns', 0)
    if turns > last_turn:
        last_progress, last_turn = now, turns
    if status.get('phase') == 'paused' and now - status.get('time', 0) < 10:
        last_progress = now
    reason = None
    if now - started >= maximum:
        reason = 'wall_limit'
    elif now - last_progress >= stalled:
        reason = 'watchdog_stall'
    return reason, last_progress, last_turn


def stop_process(process):
    if process is not None and process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=10)


def episode_summary(folder):
    paths = sorted((folder / 'episodes').glob('*/summary.json'))
    return read_json(paths[-1]) if paths else {}


def run_attempt(args, folder, index):
    folder.mkdir(parents=True)
    config = folder / 'dosbox.conf'
    base = re.split(r'(?im)^\s*\[autoexec\]\s*$',
                    args.base_config.read_text(encoding='utf-8'))[0]
    background = getattr(args, 'background_window', False)
    if background:
        base += '\n[sdl]\noutput=surface\npriority=normal,normal\nautolock=false\n[render]\naspect=false\nscaler=normal2x\n[mixer]\nnosound=true\n'
    config.write_text(base + '\n[sdl]\nfullscreen=false\n[autoexec]\nmount c "' +
                      str(args.game_dir) + '"\nc:\nciv\n', encoding='utf-8')
    stop = folder / 'STOP'
    status_path = folder / 'status.json'
    game = bot = None
    started = last_progress = time.time()
    last_turn = 0
    forced = None
    creationflags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
    with (folder / 'bot.log').open('w', encoding='utf-8') as stdout, \
            (folder / 'bot-error.log').open('w', encoding='utf-8') as stderr, \
            (folder / 'dosbox.log').open('w', encoding='utf-8') as game_log:
        try:
            environment = dict(os.environ)
            environment.update(getattr(args,'bot_environment',{}))
            startup = None
            if background:
                environment.update(SDL_VIDEODRIVER='windib', CIVBOT_BACKGROUND_WINDOW='1')
                startup = subprocess.STARTUPINFO()
                startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startup.wShowWindow = 4  # SW_SHOWNOACTIVATE; independent window
            game = subprocess.Popen([str(args.dosbox), '-conf', str(config)],
                                    stdout=game_log, stderr=game_log, env=environment, startupinfo=startup)
            # Wait only for this process's window; never attach to an existing game.
            import winio
            deadline = time.time() + 45
            while game.poll() is None and time.time() < deadline:
                if args.stop.exists():
                    forced = 'user_stop'
                    break
                if winio.find_dosbox(game.pid):
                    break
                time.sleep(.5)
            else:
                forced = 'dosbox_start_failed'
            if forced is None:
                command = [str(args.bot), '--dosbox-pid', str(game.pid), '--new-game',
                           args.difficulty, '--no-wait',
                           '--runs-dir', str(folder / 'episodes'), '--label', f'batch-{index}',
                           '--split', args.split, '--seed', str(args.seed + index),
                           '--status-file', str(status_path), '--stop-file', str(stop)]
                if Path(args.bot).suffix.lower()=='.py':command.insert(0,sys.executable)
                if getattr(args,'civilization',None):command += ['--civilization',args.civilization]
                if getattr(args,'exploration_policy',None):command += ['--exploration-policy',args.exploration_policy]
                context=getattr(args,'comparison_context',None)
                if context:
                    position=command.index('--new-game');del command[position:position+2]
                    command += ['--comparison-context',str(context)]
                if args.turns:
                    command += ['--turns', str(args.turns)]
                if getattr(args, 'bot_profile', 'standard') != 'standard':
                    command += ['--bot-profile', args.bot_profile]
                if getattr(args,'city_roads','early')=='off':
                    command += ['--city-roads','off']
                if args.brain:
                    command += ['--brain', args.brain]
                if getattr(args,'defense_model',None):
                    command += ['--defense-model',str(args.defense_model)]
                if args.brain_cpu:
                    command += ['--brain-cpu']
                if getattr(args, 'production_memory', None):
                    command += ['--production-memory', str(args.production_memory)]
                bot = subprocess.Popen(command, stdout=stdout, stderr=stderr, env=environment,
                                       creationflags=creationflags)
                while bot.poll() is None:
                    if time.time() >= getattr(args, 'batch_deadline', float('inf')):
                        forced = 'batch_time_limit'
                        break
                    if args.stop.exists():
                        forced = 'user_stop'
                        break
                    if game.poll() is not None:
                        forced = 'dosbox_closed'
                        break
                    forced, last_progress, last_turn = watchdog(
                        read_json(status_path), time.time(), started, last_progress,
                        last_turn, args.stall_seconds, args.max_seconds)
                    if forced:
                        break
                    time.sleep(1)
        except KeyboardInterrupt:
            forced = 'user_stop'
        except Exception as exc:
            forced = 'runner_error'
            (folder / 'runner-error.txt').write_text(repr(exc), encoding='utf-8')
        finally:
            if bot is not None and bot.poll() is None:
                stop.touch()
                try:
                    bot.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    stop_process(bot)
            # These are only the exact processes this attempt created.
            stop_process(game)
    summary = episode_summary(folder)
    result = {'attempt': index, 'directory': str(folder),
              'outcome': classify(summary, forced),
              'reason': forced or summary.get('reason', 'missing_summary'),
              'seconds': round(time.time() - started, 2),
              'completed_turns': summary.get('completed_turns', last_turn),
              'summary': summary}
    save(folder / 'result.json', result)
    return result


def run_batch(args, attempt=run_attempt):
    args.output.mkdir(parents=True, exist_ok=True)
    state_path = args.output / 'batch.json'
    state = read_json(state_path)
    settings = {k: str(getattr(args, k, None)) for k in
                ('bot', 'dosbox', 'base_config', 'game_dir', 'difficulty', 'turns',
                 'brain', 'brain_cpu', 'split', 'seed', 'stall_seconds', 'max_seconds',
                 'production_memory')}
    if getattr(args, 'bot_profile', 'standard') != 'standard':
        settings['bot_profile'] = args.bot_profile
    if getattr(args,'city_roads','early')=='off':
        settings['city_roads']='off'
    if getattr(args, 'background_window', False):
        settings['background_window'] = 'True'
    memory_path = getattr(args, 'production_memory', None)
    settings['memory_sha256'] = hashlib.sha256(Path(memory_path).read_bytes()).hexdigest() if memory_path else 'disabled'
    if state and state.get('settings') != settings:
        raise ValueError('Existing batch settings differ. Use another output directory.')
    state = state or {'settings': settings, 'attempts': [], 'phase': 'ready'}
    # Recover an interrupted supervisor without reusing or overwriting attempts.
    known = {r['attempt'] for r in state['attempts']}
    for folder in sorted(args.output.glob('attempt-*')):
        index = int(folder.name.split('-')[-1])
        if index not in known:
            result = read_json(folder / 'result.json') or {
                'attempt': index, 'directory': str(folder), 'outcome': 'technical_failure',
                'reason': 'supervisor_interrupted', 'completed_turns': 0}
            state['attempts'].append(result)
    state['attempts'].sort(key=lambda row: row['attempt'])
    state.setdefault('started_at', time.time())
    args.batch_deadline = state['started_at'] + getattr(args, 'max_hours', 168) * 3600
    state['limits'] = {'games': args.games, 'attempts': args.max_attempts,
        'max_hours': getattr(args, 'max_hours', 168),
        'continue_on_failure': getattr(args, 'continue_on_failure', False),
        'failure_cooldown': getattr(args, 'failure_cooldown', 60)}
    while True:
        done = sum(r['outcome'] in ('defeat', 'horizon') for r in state['attempts'])
        state.update(completed_trials=done, target_trials=args.games)
        recent = state['attempts'][-args.failure_limit:]
        if args.stop.exists():
            state['phase'] = 'stopped'
        elif time.time() - state['started_at'] >= getattr(args, 'max_hours', 168) * 3600:
            state['phase'] = 'time_limit'
        elif done >= args.games:
            state['phase'] = 'complete'
        elif len(state['attempts']) >= args.max_attempts:
            state['phase'] = 'attempt_limit'
        elif not getattr(args, 'continue_on_failure', False) and len(recent) == args.failure_limit and all(
                r['outcome'] == 'technical_failure' for r in recent):
            state['phase'] = 'needs_attention'
        else:
            state['phase'] = 'running'
        save(state_path, state)
        write_progress(args.output, state)
        if state['phase'] != 'running':
            state.pop('active_attempt', None)
            save(state_path, state)
            print(f"Batch {state['phase']}: {done}/{args.games} trials, "
                  f"{len(state['attempts'])} attempts.", flush=True)
            return state
        index = max((r['attempt'] for r in state['attempts']), default=0) + 1
        state['active_attempt'] = index
        save(state_path, state)
        write_progress(args.output, state)
        print(f'Starting attempt {index}; {done}/{args.games} trials complete.', flush=True)
        result = attempt(args, args.output / f'attempt-{index:04d}', index)
        state['attempts'].append(result)
        save(state_path, state)
        if result['outcome'] == 'user_stop':
            state['phase'] = 'stopped'
            state.pop('active_attempt', None)
            save(state_path, state)
            write_progress(args.output, state)
            return state
        if (result['outcome'] == 'technical_failure' and
                getattr(args, 'continue_on_failure', False)):
            state['phase'] = 'cooldown'
            state.pop('active_attempt', None)
            save(state_path, state)
            write_progress(args.output, state)
            print(f"Attempt {index}: {result['reason']}; cooling down before restart.", flush=True)
            deadline = time.monotonic() + min(getattr(args, 'failure_cooldown', 60),
                                             max(0, args.batch_deadline - time.time()))
            while time.monotonic() < deadline and not args.stop.exists():
                time.sleep(min(1, max(0, deadline - time.monotonic())))


def write_progress(folder, state):
    attempts = state['attempts']
    lines = ['# Civ I autoplay progress', '', f"Status: {state['phase']}", '',
             f"Active attempt: {state.get('active_attempt', 'none')}", '',
             f"Attempts recorded: {len(attempts)}; completed trials: {state.get('completed_trials', 0)}.",
             'A turn horizon is survival, not victory. Unknown exits are not counted as defeats.', '',
             '| Attempt | Turns | Process result | Episode label |', '|---|---:|---|---|']
    for row in attempts:
        label = row.get('summary', {}).get('outcome', {}).get('outcome', 'unknown')
        lines.append(f"| {row['attempt']} | {row.get('completed_turns', 0)} | {row['reason']} | {label} |")
    (folder / 'PROGRESS.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')


def set_awake(enabled):
    """Execution-scoped power request; does not modify global power settings."""
    if os.name != 'nt':
        return
    import ctypes
    flags = 0x80000000 | (0x00000001 | 0x00000002 if enabled else 0)
    if not ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(flags)):
        raise OSError('Windows rejected the keep-awake request')


def main():
    root = Path(sys.executable).parent if getattr(sys, 'frozen', False) else Path(__file__).parent
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--games', type=int, default=5, help='completed trials, including turn-horizon truncations')
    ap.add_argument('--turns', type=int, default=300, help='turn horizon; 0 disables the turn limit')
    ap.add_argument('--max-attempts', type=int, default=15)
    ap.add_argument('--failure-limit', type=int, default=3)
    ap.add_argument('--stall-seconds', type=int, default=600)
    ap.add_argument('--max-seconds', type=int, default=10800)
    ap.add_argument('--continue-on-failure', action='store_true',
                    help='restart after technical failures, with a cooldown, within total limits')
    ap.add_argument('--failure-cooldown', type=float, default=60)
    ap.add_argument('--max-hours', type=float, default=168)
    ap.add_argument('--keep-awake', action='store_true', help='prevent idle sleep/display timeout while runner lives')
    ap.add_argument('--difficulty', choices=['chieftain','warlord','prince','king','emperor'], default='prince')
    ap.add_argument('--brain')
    ap.add_argument('--bot-profile', choices=tuple(bot_profiles.ACTIVE_NAMES), default=bot_profiles.DEFAULT_PROFILE)
    ap.add_argument('--background-window', action='store_true', help='experimental SDL windib window-targeted input/capture')
    ap.add_argument('--brain-cpu', action='store_true')
    ap.add_argument('--production-memory', type=Path)
    ap.add_argument('--city-roads',choices=('off','early'),default='early')
    ap.add_argument('--split', choices=['train','eval'], default='train')
    ap.add_argument('--seed', type=int, default=100)
    ap.add_argument('--bot', type=Path, default=root / 'Civ Auto Player.exe')
    ap.add_argument('--dosbox', type=Path, default=Path(r'C:\Program Files (x86)\DOSBox-0.74-3\DOSBox.exe'))
    ap.add_argument('--base-config', type=Path, default=Path(os.environ.get('LOCALAPPDATA', '.')) / 'DOSBox/dosbox-0.74-3.conf')
    ap.add_argument('--game-dir', type=Path, default=Path.home() / 'Downloads/CIVILIZATION')
    args = ap.parse_args()
    if args.production_memory:
        if not args.brain:
            ap.error('--production-memory requires --brain')
        args.production_memory = args.production_memory.resolve()
        if not args.production_memory.is_file():
            ap.error('production memory file does not exist')
    if args.max_hours <= 0 or args.failure_cooldown < 0:
        ap.error('--max-hours must be positive and --failure-cooldown nonnegative')
    if args.turns < 0:
        ap.error('--turns must be nonnegative (0 disables the turn limit)')
    for key in ('games','max_attempts','failure_limit','stall_seconds','max_seconds'):
        if getattr(args, key) < 1:
            ap.error(f'--{key.replace("_", "-")} must be positive')
    for key in ('bot', 'dosbox', 'base_config', 'game_dir'):
        value = getattr(args, key).resolve()
        if not value.exists():
            ap.error(f'{key}: {value} does not exist')
        setattr(args, key, value)
    args.output = args.output.resolve()
    args.stop = args.output / 'STOP'
    args.output.mkdir(parents=True, exist_ok=True)
    # OS lock releases even after a crash, unlike a stale PID/sentinel lock.
    import msvcrt
    lock = (args.output / 'supervisor.lock').open('a+b')
    lock.seek(0)
    lock.write(b'0')
    lock.flush()
    lock.seek(0)
    try:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        lock.close()
        ap.error('This batch already has an active supervisor.')
    awake_requested = False
    try:
        if args.keep_awake:
            set_awake(True)
            awake_requested = True
        run_batch(args)
    except KeyboardInterrupt:
        print('Batch stopped. Re-run the same command to resume.', flush=True)
    finally:
        try:
            if awake_requested:
                set_awake(False)
        finally:
            lock.close()


if __name__ == '__main__':
    main()
