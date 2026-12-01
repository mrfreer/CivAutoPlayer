"""Launch a private copy of the attack save and passively record human play."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import background_window
import gamestate
import paired_comparison as paired
import winio


def prepare():
    package = Path(paired.read(ROOT / 'build/roster-followthrough-candidate.json')['folder'])
    survey = paired.read(ROOT / 'build/attack-operation-survey-latest.json')
    start = next(row for row in survey['rows'] if row.get('qualified'))
    save = Path(start['source'])
    if paired.digest(save) != start['save_sha256']:
        raise ValueError('The surveyed attack save has changed')
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    output = ROOT / 'batches' / f'human-play-{stamp}'
    game = output / 'game'
    paired.copy_game_assets(package / 'game', game)
    for suffix in ('.SVE', '.MAP'):
        shutil.copyfile(save.with_suffix(suffix), game / ('CIVIL0' + suffix))
    config = output / 'dosbox.conf'
    base = (package / 'dosbox-base.conf').read_text(encoding='utf-8')
    base = re.split(r'(?im)^\s*\[autoexec\]\s*$', base)[0]
    config.write_text(base + f'\n[sdl]\noutput=surface\nfullscreen=false\n'
                      f'\n[autoexec]\nmount c "{game}"\nc:\nciv\n', encoding='utf-8')
    paired.write(output / 'session.json', dict(
        phase='prepared', source=str(save), save_sha256=start['save_sha256'],
        expected_native_turn=start['native_turn'], player_civ=start['base']['owner'],
        expected_base={key: start['base'][key] for key in ('id', 'x', 'y', 'name')},
        local_only=True, recording_minutes=20))
    (output / 'TELEMETRY_LOCAL_ONLY').touch()
    (output / 'notes.txt').write_text(
        'Optional notes\n\nTurn or year:\nWhat I chose:\nWhat I ruled out and why:\n',
        encoding='utf-8')
    return output, package / 'dosbox/DOSBox.exe', config


def record(output, game_process):
    session_path = output / 'session.json'
    session = paired.read(session_path)
    session.update(phase='waiting_for_save', dosbox_pid=game_process.pid)
    paired.write(session_path, session)
    frames = output / 'frames'
    frames.mkdir()
    hwnd = state = previous_frame = previous_state = None
    frame_index = 0
    loaded = False
    deadline = time.monotonic() + 20 * 60
    stop_reason = 'time_limit'
    try:
        with (output / 'timeline.jsonl').open('w', encoding='utf-8') as log:
            while game_process.poll() is None and time.monotonic() < deadline and not (output / 'STOP').exists():
                hwnd = hwnd or winio.find_dosbox(game_process.pid)
                if hwnd is None:
                    time.sleep(.5)
                    continue
                state = state or gamestate.GameState(hwnd)
                snapshot = state.snapshot()
                entry = dict(time=datetime.now(timezone.utc).isoformat())
                if snapshot is not None and not loaded:
                    base = session['expected_base']
                    loaded = (snapshot.native_turn == session['expected_native_turn']
                              and any(all(city[key] == value for key, value in base.items())
                                      for city in snapshot.cities(session['player_civ'])))
                    if loaded:
                        deadline = time.monotonic() + 20 * 60
                        session['phase'] = 'recording'
                        paired.write(session_path, session)
                        print('Save detected. Recording your game. Close DOSBox when finished.', flush=True)
                if loaded and snapshot is not None:
                    me = session['player_civ']
                    current = dict(native_turn=snapshot.native_turn, cities=snapshot.cities(me),
                                   units=snapshot.units(me), gold=snapshot.gold(me),
                                   selected_unit=snapshot.selected_unit_id(me))
                    if current != previous_state:
                        entry['state'] = current
                        previous_state = current
                if loaded:
                    try:
                        picture = background_window.capture(hwnd)
                        pixels = picture.tobytes()
                        if pixels != previous_frame:
                            frame_index += 1
                            path = frames / f'{frame_index:05d}.png'
                            picture.save(path)
                            entry['frame'] = path.relative_to(output).as_posix()
                            previous_frame = pixels
                    except (OSError, RuntimeError) as exc:
                        session['last_capture_error'] = str(exc)
                if len(entry) > 1:
                    log.write(json.dumps(entry) + '\n')
                    log.flush()
                time.sleep(.75)
        if game_process.poll() is not None:
            stop_reason = 'game_closed'
        elif (output / 'STOP').exists():
            stop_reason = 'user_stop'
    except KeyboardInterrupt:
        stop_reason = 'user_stop'
    except Exception:
        stop_reason = 'recorder_error'
        raise
    finally:
        session.update(phase='finished', stop_reason=stop_reason, save_detected=loaded, frames=frame_index)
        paired.write(session_path, session)
        print(f'Recording folder: {output}', flush=True)


if __name__ == '__main__':
    output, dosbox, config = prepare()
    print('In DOSBox, choose VGA, sound and mouse/keyboard, then Load Game.')
    print('Use drive C and load the only save. You have full control.', flush=True)
    print(f'Recording folder: {output}', flush=True)
    process = subprocess.Popen([str(dosbox), '-conf', str(config)], cwd=output,
                               env=dict(os.environ, SDL_VIDEODRIVER='windib'))
    record(output, process)
