"""Bounded two-DOSBox background keyboard isolation test, no game automation.

Launches only dedicated shell processes, writes separate marker files, closes
only those processes, and preserves results. Does not move focus or the cursor.
"""
import ctypes
from ctypes import wintypes as wt
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from background_window import capture
DOSBOX = Path(r'C:\Program Files (x86)\DOSBox-0.74-3\DOSBox.exe')
u = ctypes.WinDLL('user32', use_last_error=True)
u.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
u.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
CALLBACK = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)


def window(pid):
    found = []
    def visit(hwnd, unused):
        owner = wt.DWORD()
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        title = ctypes.create_unicode_buffer(512)
        u.GetWindowTextW(hwnd, title, 512)
        if owner.value == pid and 'Cpu speed' in title.value:
            found.append(hwnd)
        return True
    u.EnumWindows(CALLBACK(visit), 0)
    return found[0] if found else None


def tap(hwnd, vk, scan):
    for message, flags in ((0x100, 1 | scan << 16),
                           (0x101, 1 | scan << 16 | 3 << 30)):
        if not u.PostMessageW(hwnd, message, vk, flags):
            raise ctypes.WinError(ctypes.get_last_error())
        time.sleep(.045)


def command(hwnd, text):
    # MapVirtualKey supplies keyboard scan codes; these commands use ASCII only.
    for char in text:
        if char == '>':
            u.PostMessageW(hwnd, 0x100, 0x10, 1 | 0x2A << 16)
            tap(hwnd, 0xBE, 0x34)
            u.PostMessageW(hwnd, 0x101, 0x10, 1 | 0x2A << 16 | 3 << 30)
        else:
            vk = 0xBE if char == '.' else ord(char.upper())
            tap(hwnd, vk, u.MapVirtualKeyW(vk, 0))
    tap(hwnd, 13, 0x1C)


def main():
    output = ROOT / 'benchmarks' / ('parallel-probe-' + time.strftime('%Y%m%d-%H%M%S'))
    output.mkdir(parents=True, exist_ok=False)
    processes, logs = [], []
    result = {'backend': 'SDL windib + window keyboard messages', 'workers': []}
    try:
        for name in ('alpha', 'bravo'):
            folder = output / name
            folder.mkdir()
            config = folder / 'dosbox.conf'
            config.write_text('[sdl]\nfullscreen=false\noutput=surface\n'
                              'priority=normal,normal\nautolock=false\n'
                              '[cpu]\ncycles=10000\n[mixer]\nnosound=true\n'
                              '[autoexec]\nmount c "' + str(folder) + '"\nc:\n', encoding='utf-8')
            log = (folder / 'dosbox.log').open('w')
            logs.append(log)
            env = dict(os.environ, SDL_VIDEODRIVER='windib')
            startup = subprocess.STARTUPINFO()
            startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startup.wShowWindow = 0  # hidden; no focus stealing
            process = subprocess.Popen([str(DOSBOX), '-conf', str(config)],
                                       env=env, startupinfo=startup, stdout=log, stderr=log)
            processes.append(process)
            deadline = time.monotonic() + 20
            hwnd = None
            while time.monotonic() < deadline and process.poll() is None:
                hwnd = window(process.pid)
                if hwnd:
                    break
                time.sleep(.2)
            if not hwnd:
                raise RuntimeError(f'{name}: no DOSBox window')
            result['workers'].append({'name': name, 'pid': process.pid, 'hwnd': hwnd})
        time.sleep(2)
        for worker in result['workers']:
            name = worker['name']
            command(worker['hwnd'], f'echo {name}>{name}.txt')
        time.sleep(2)
        for worker in result['workers']:
            folder = output / worker['name']
            markers = {p.name.lower(): p.read_text(errors='replace').strip() for p in folder.glob('*') if p.suffix.lower() == '.txt'}
            worker['markers'] = markers
            worker['passed'] = markers == {worker['name'] + '.txt': worker['name']}
            image = capture(worker['hwnd'])
            image.save(folder / 'client.png')
            worker['capture_colors'] = len(image.getcolors(image.width * image.height))
            worker['capture_passed'] = worker['capture_colors'] > 1
        result['passed'] = all(w['passed'] and w['capture_passed'] for w in result['workers'])
    except Exception as exc:
        result.update(passed=False, error=repr(exc))
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=10)
        for log in logs:
            log.close()
        (output / 'result.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))
    print(output)


if __name__ == '__main__':
    main()
