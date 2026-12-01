"""Low-level Windows helpers: find the DOSBox window, capture it, send keys.

DOSBox (SDL 1.2) reads hardware scancodes, so keys are sent with SendInput
using KEYEVENTF_SCANCODE while the DOSBox window has focus.
"""
import ctypes
import ctypes.wintypes as wt
import time
import os
from contextlib import contextmanager

from PIL import ImageGrab

user32 = ctypes.WinDLL("user32", use_last_error=True)
try:
    ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)  # real pixel coordinates
except Exception:
    user32.SetProcessDPIAware()

GAME_W, GAME_H = 320, 200
TARGET_HWND = None
INPUT_GUARD = None


@contextmanager
def guard_inputs(check):
    global INPUT_GUARD
    previous=INPUT_GUARD;INPUT_GUARD=check
    try:yield
    finally:INPUT_GUARD=previous
BACKGROUND = os.environ.get('CIVBOT_BACKGROUND_WINDOW') == '1'


def ready(hwnd):
    return bool(user32.IsWindow(hwnd)) if BACKGROUND else user32.GetForegroundWindow() == hwnd

# --- window discovery -------------------------------------------------------

EnumWindowsProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)


def find_dosbox(pid=None):
    found = []

    def cb(hwnd, _):
        if pid is not None:
            owner = wt.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            if owner.value != pid:
                return True
        if user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            if buf.value.startswith("DOSBox") and "Cpu speed" in buf.value:
                found.append(hwnd)
        return True

    user32.EnumWindows(EnumWindowsProc(cb), 0)
    return found[0] if found else None


def window_title(hwnd):
    n = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def game_running(hwnd):
    """DOSBox's title names the running program; at the DOS prompt it's DOSBOX."""
    title = window_title(hwnd)
    return "Program:" in title and "DOSBOX" not in title.split("Program:")[-1]


def focus(hwnd):
    """Bring DOSBox to the front. Returns True only if it really has focus."""
    if BACKGROUND:
        return ready(hwnd)
    for _ in range(5):
        if user32.GetForegroundWindow() == hwnd:
            return True
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        fg = user32.GetForegroundWindow()
        fg_thread = user32.GetWindowThreadProcessId(fg, None)
        me = ctypes.windll.kernel32.GetCurrentThreadId()
        # Borrow the foreground thread's input state so Windows allows the switch.
        user32.AttachThreadInput(me, fg_thread, True)
        user32.keybd_event(0x12, 0, 0, 0)        # tap Alt
        user32.keybd_event(0x12, 0, 2, 0)
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
        user32.AttachThreadInput(me, fg_thread, False)
        time.sleep(0.2)
    return user32.GetForegroundWindow() == hwnd


def client_rect(hwnd):
    r = wt.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(r))
    pt = wt.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    return pt.x, pt.y, pt.x + r.right, pt.y + r.bottom


def capture(hwnd):
    """Return the game screen as a 320x200 RGB image (nearest-neighbour)."""
    if BACKGROUND:
        from background_window import capture as window_capture
        img = window_capture(hwnd)
    else:
        x0, y0, x1, y1 = client_rect(hwnd)
        img = ImageGrab.grab(bbox=(x0, y0, x1, y1), all_screens=True)
    w, h = img.size
    # Sample the centre of each emulated pixel so colours stay exact.
    out = img.resize((GAME_W, GAME_H), resample=0,
                     box=(w / GAME_W / 2 - 0.5, h / GAME_H / 2 - 0.5,
                          w - w / GAME_W / 2 + 0.5, h - h / GAME_H / 2 + 0.5))
    return out.convert("RGB")


# --- mouse ------------------------------------------------------------------
# Needs autolock=false in the DOSBox config, so the game cursor follows the
# Windows cursor instead of being captured.

def click(hwnd, gx, gy, button="left", allow_menu_bar=False):
    """Click at game coordinates (0..319, 0..199)."""
    if INPUT_GUARD is not None:INPUT_GUARD(hwnd)
    if BACKGROUND:
        from background_window import u
        if not ready(hwnd):
            raise NotFocused('Background target closed')
        if gy < 8 and not allow_menu_bar:
            return
        x0, y0, x1, y1 = client_rect(hwnd)
        x, y = int((gx + .5) * (x1-x0)/GAME_W), int((gy+.5)*(y1-y0)/GAME_H)
        point = x | (y << 16)
        for message, state in ((0x200, 0), (0x201 if button == 'left' else 0x204, 1 if button == 'left' else 2),
                               (0x202 if button == 'left' else 0x205, 0)):
            if not u.PostMessageW(hwnd, message, state, point):
                raise ctypes.WinError(ctypes.get_last_error())
            time.sleep(.1)
        u.PostMessageW(hwnd, 0x200, 0, int(4*(x1-x0)/GAME_W) | (int(196*(y1-y0)/GAME_H) << 16))
        time.sleep(.5)
        return
    if user32.GetForegroundWindow() != hwnd:
        raise NotFocused("Target DOSBox is not in front - click not sent")
    if gy < 8 and not allow_menu_bar:
        return  # the menu bar: only opened deliberately, via Alt+letter
    x0, y0, x1, y1 = client_rect(hwnd)
    sx, sy = (x1 - x0) / GAME_W, (y1 - y0) / GAME_H
    X, Y = int(x0 + (gx + 0.5) * sx), int(y0 + (gy + 0.5) * sy)
    # Wiggle so SDL sees motion and updates the emulated mouse position.
    user32.SetCursorPos(X - 3, Y - 3)
    time.sleep(0.05)
    user32.SetCursorPos(X, Y)
    time.sleep(0.12)
    down, up = (0x2, 0x4) if button == "left" else (0x8, 0x10)
    if user32.GetForegroundWindow() != hwnd:
        raise NotFocused("Target DOSBox lost focus - click not sent")
    user32.mouse_event(down, 0, 0, 0, 0)
    time.sleep(0.08)
    user32.mouse_event(up, 0, 0, 0, 0)
    time.sleep(0.5)          # let the game act on the click before moving
    # Park the pointer in the empty bottom-left of the side panel so the
    # game's cursor never sits on top of text the bot needs to read.
    user32.SetCursorPos(int(x0 + 4 * sx), int(y0 + 196 * sy))


# --- keyboard ---------------------------------------------------------------

class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class INPUT(ctypes.Structure):
    class _U(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("pad", ctypes.c_byte * 32)]
    _anonymous_ = ("u",)
    _fields_ = [("type", wt.DWORD), ("u", _U)]


KEYEVENTF_EXTENDED, KEYEVENTF_KEYUP, KEYEVENTF_SCANCODE = 0x1, 0x2, 0x8

# Set-1 scancodes. Numpad keys are used for unit movement in Civ.
SCAN = {
    "esc": 0x01, "enter": 0x1C, "space": 0x39, "tab": 0x0F, "bksp": 0x0E,
    "lshift": 0x2A, "ctrl": 0x1D, "alt": 0x38,
    "f1": 0x3B, "f2": 0x3C, "f3": 0x3D, "f4": 0x3E, "f5": 0x3F,
    "f6": 0x40, "f7": 0x41, "f8": 0x42, "f9": 0x43, "f10": 0x44, "f11": 0x57, "f12": 0x58,
    "kp7": 0x47, "kp8": 0x48, "kp9": 0x49, "kp4": 0x4B, "kp5": 0x4C,
    "kp6": 0x4D, "kp1": 0x4F, "kp2": 0x50, "kp3": 0x51,
    "up": (0x48, True), "down": (0x50, True),
    "left": (0x4B, True), "right": (0x4D, True),
}
for i, ch in enumerate("1234567890"):
    SCAN[ch] = 0x02 + i
for row, start in (("qwertyuiop", 0x10), ("asdfghjkl", 0x1E), ("zxcvbnm", 0x2C)):
    for i, ch in enumerate(row):
        SCAN[ch] = start + i


def _send(scan, up, ext=False):
    flags = KEYEVENTF_SCANCODE | (KEYEVENTF_KEYUP if up else 0)
    if ext:
        flags |= KEYEVENTF_EXTENDED
    inp = INPUT(type=1)
    inp.ki = KEYBDINPUT(0, scan, flags, 0, 0)
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


class NotFocused(RuntimeError):
    """DOSBox isn't the active window: the key was NOT sent."""


def _dosbox_in_front():
    fg = user32.GetForegroundWindow()
    if TARGET_HWND is not None and fg != TARGET_HWND:
        return False
    if not fg:
        return False
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(fg, buf, 256)
    return buf.value.startswith("DOSBox") and "Cpu speed" in buf.value


def key(name, hold=0.05, mods=()):
    """Tap a key, optionally with modifiers, e.g. key('s', mods=['alt']).

    Refuses (raises NotFocused) unless DOSBox is the foreground window, so
    keystrokes can never land in another program."""
    if INPUT_GUARD is not None:INPUT_GUARD(TARGET_HWND)
    if BACKGROUND:
        from background_window import u
        if TARGET_HWND is None or not ready(TARGET_HWND):
            raise NotFocused('No live background target')
        def post(k, up):
            value = SCAN[k.lower()]
            scan, ext = (value, False) if isinstance(value, int) else value
            vk = user32.MapVirtualKeyW(scan | (0xE000 if ext else 0), 3)
            # Distinguish keypad arrows from extended navigation keys.
            if k.startswith('kp'):
                vk = {'kp7':0x24,'kp8':0x26,'kp9':0x21,'kp4':0x25,'kp5':0x0C,
                      'kp6':0x27,'kp1':0x23,'kp2':0x28,'kp3':0x22}[k]
            flags = 1 | (scan << 16) | (int(ext) << 24) | ((3 << 30) if up else 0)
            if not u.PostMessageW(TARGET_HWND, 0x101 if up else 0x100, vk, flags):
                raise ctypes.WinError(ctypes.get_last_error())
        pressed = []
        try:
            for modifier in mods:
                post(modifier, False)
                pressed.append(modifier)
            post(name, False)
            time.sleep(hold)
            post(name, True)
        finally:
            for modifier in reversed(pressed):
                post(modifier, True)
        time.sleep(.04)
        return
    if not _dosbox_in_front():
        raise NotFocused(f"DOSBox not in front - key {name!r} not sent")
    def split(k):
        v = SCAN[k]
        return (v, False) if isinstance(v, int) else v
    for m in mods:
        _send(*split(m)[:1], up=False)
    sc, ext = split(name.lower())
    _send(sc, False, ext)
    time.sleep(hold)
    _send(sc, True, ext)
    for m in reversed(mods):
        _send(*split(m)[:1], up=True)
    time.sleep(0.04)


def type_text(text, interval=0):
    for ch in text:
        if ch == " ":
            key("space")
        elif ch.isupper():
            key(ch.lower(), mods=["lshift"])
        else:
            key(ch)
        if interval:time.sleep(interval)
