"""Freeze ordinary Prince starts before founding, using the native Save menu."""
import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--maps', type=int, default=4)
    parser.add_argument('--allow-empty-turn', action='store_true',
                        help='Use native turn 1 if the game offers no Save command at turn zero')
    args = parser.parse_args()
    if not 1 <= args.maps <= 30:
        parser.error('Choose 1 to 30 maps')
    import paired_comparison as paired
    package = Path(paired.read(ROOT / 'build/roster-followthrough-candidate.json')['folder'])
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    folder = ROOT / 'build' / f'turn-zero-starts-{stamp}'
    glyphs = folder / 'appdata/CivAutoPlayer/glyphs.json'
    glyphs.parent.mkdir(parents=True)
    shutil.copyfile(package / 'comparison-glyphs.json', glyphs)
    os.environ.update(CIVBOT_BACKGROUND_WINDOW='1', SDL_VIDEODRIVER='windib',
                      LOCALAPPDATA=str(folder / 'appdata'))
    import civbot
    import menus
    import winio

    base = (package / 'dosbox-base.conf').read_text(encoding='utf-8')
    base = re.split(r'(?im)^\s*\[autoexec\]\s*$', base)[0]
    rows = []
    previous_hashes = {s['map_sha256'] for manifest in (ROOT/'comparisons').glob('profile-tournament-*/plan.json')
                       for s in paired.read(manifest).get('starts', [])}
    for index in range(1, args.maps + 1):
        output = folder / f'start-{index:02d}'
        game = output / 'game'
        paired.copy_game_assets(package / 'game', game)
        config = output / 'dosbox.conf'
        config.write_text(base + f'\n[sdl]\noutput=surface\nfullscreen=false\n'
                          f'\n[autoexec]\nmount c "{game}"\nc:\nciv\n', encoding='utf-8')
        startup = subprocess.STARTUPINFO()
        startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startup.wShowWindow = 4
        with (output / 'dosbox.log').open('w') as log:
            process = subprocess.Popen([str(package / 'dosbox/DOSBox.exe'), '-conf', str(config)],
                                       startupinfo=startup, stdout=log, stderr=log)
        try:
            print(f'Preparing {output}', flush=True)
            hwnd = None
            deadline = time.monotonic() + 35
            while hwnd is None and time.monotonic() < deadline and process.poll() is None:
                hwnd = winio.find_dosbox(process.pid)
                time.sleep(.2)
            if not hwnd:
                raise RuntimeError('DOSBox window unavailable')
            winio.TARGET_HWND = hwnd
            civbot.LOG_DIR = str(output)
            if not civbot.start_new_game(hwnd, 'prince'):
                raise RuntimeError('Fresh game setup failed')
            bot = civbot.Bot(hwnd)
            snapshot = bot.snap(max_age=0)
            if snapshot is None or snapshot.native_turn != 0 or snapshot.cities(1):
                raise RuntimeError('Expected an unplayed Roman turn-zero start')
            if not any(unit['type'] == 'Settlers' for unit in snapshot.units(1)):
                raise RuntimeError('No initial Roman Settlers verified')
            frame = bot.grab()
            frame.img.save(output / 'before-save.png')
            bot.press('g', mods=['alt'])
            time.sleep(.6)
            menu = bot.grab()
            menu.img.save(output / 'game-menu.png')
            item = menus.find_text(menu, 'Save', x0=20, x1=105, y1=100)
            if item is None and args.allow_empty_turn:
                initial_settlers = {(u['id'], u['x'], u['y']) for u in snapshot.units(1)
                                    if u['type'] == 'Settlers'}
                bot.press('esc')
                for _ in snapshot.units(1):
                    current = bot.snap(max_age=0)
                    if current.native_turn != 0:
                        break
                    frame = bot.grab()
                    if not frame.is_map_view() or frame.has_popup():
                        raise RuntimeError('Unverified empty-turn screen')
                    bot.press('space')
                    time.sleep(1.5)
                snapshot = bot.snap(max_age=0)
                if snapshot.native_turn != 1 or snapshot.cities(1):
                    raise RuntimeError('Could not verify a single empty turn')
                if initial_settlers != {(u['id'], u['x'], u['y']) for u in snapshot.units(1)
                                        if u['type'] == 'Settlers'}:
                    raise RuntimeError('The initial Settlers changed during the empty turn')
                bot.press('g', mods=['alt'])
                time.sleep(.6)
                menu = bot.grab()
                menu.img.save(output / 'game-menu-turn-01.png')
                item = menus.find_text(menu, 'Save', x0=20, x1=105, y1=100)
            if item is None:
                raise RuntimeError('Save menu unavailable')
            bot.click_and_wait(menu, item[1], item[0] + 3)
            save = game / 'CIVIL0.SVE'
            mapfile = game / 'CIVIL0.MAP'
            entered_drive = entered_slot = False
            for stage in range(20):
                time.sleep(.6)
                if save.exists() and save.stat().st_size == 37856 and mapfile.exists() and mapfile.stat().st_size:
                    break
                frame = bot.grab()
                text = ' '.join(t for _, _, t in menus.rows(frame))
                frame.img.save(output / f'save-stage-{stage:02d}.png')
                if 'Which drive contains your' in text and not entered_drive:
                    bot.press('enter')
                    entered_drive = True
                elif text.count('(EMPTY)') >= 4 and entered_drive and not entered_slot:
                    bot.press('enter')
                    entered_slot = True
            else:
                raise RuntimeError('Save files did not finish writing')
            if struct.unpack_from('<H', save.read_bytes())[0] != snapshot.native_turn:
                raise RuntimeError('Saving changed the native turn')
            for source in (save, mapfile):
                shutil.copyfile(source, output / source.name)
            row = dict(save=str(output / save.name), save_sha256=paired.digest(save),
                       map_sha256=paired.digest(mapfile), native_turn=snapshot.native_turn, cities=0)
            if row['map_sha256'] in {start['map_sha256'] for start in rows}:
                raise RuntimeError('Duplicate starting map')
            if row['map_sha256'] in previous_hashes:
                raise RuntimeError('Starting map already used in a tournament')
            rows.append(row)
            paired.write(folder / 'starts.json', dict(output=str(folder), starts=rows))
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=10)
    paired.write(ROOT / 'build/pre-founding-starts-latest.json', dict(output=str(folder), starts=rows))


if __name__ == '__main__':
    main()
