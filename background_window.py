"""Experimental window-targeted DOSBox input and client capture (SDL windib).

Never falls back to global input or desktop screenshots.
"""
import ctypes
from ctypes import wintypes as wt
from PIL import Image

u = ctypes.WinDLL('user32', use_last_error=True)
g = ctypes.WinDLL('gdi32', use_last_error=True)
for dll, name, arguments, result in (
    (u, 'GetDC', [wt.HWND], wt.HDC),
    (u, 'ReleaseDC', [wt.HWND, wt.HDC], ctypes.c_int),
    (u, 'PrintWindow', [wt.HWND, wt.HDC, wt.UINT], wt.BOOL),
    (u, 'PostMessageW', [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM], wt.BOOL),
    (g, 'CreateCompatibleDC', [wt.HDC], wt.HDC),
    (g, 'CreateCompatibleBitmap', [wt.HDC, ctypes.c_int, ctypes.c_int], wt.HBITMAP),
    (g, 'SelectObject', [wt.HDC, wt.HANDLE], wt.HANDLE),
    (g, 'DeleteObject', [wt.HANDLE], wt.BOOL),
    (g, 'DeleteDC', [wt.HDC], wt.BOOL),
):
    fn = getattr(dll, name)
    fn.argtypes, fn.restype = arguments, result


class Header(ctypes.Structure):
    _fields_ = [('size', wt.DWORD), ('width', wt.LONG), ('height', wt.LONG),
                ('planes', wt.WORD), ('bits', wt.WORD), ('compression', wt.DWORD),
                ('image_size', wt.DWORD), ('xppm', wt.LONG), ('yppm', wt.LONG),
                ('used', wt.DWORD), ('important', wt.DWORD)]


g.GetDIBits.argtypes = [wt.HDC, wt.HBITMAP, wt.UINT, wt.UINT,
                       ctypes.c_void_p, ctypes.POINTER(Header), wt.UINT]


def capture(hwnd):
    rect = wt.RECT()
    if not u.GetClientRect(hwnd, ctypes.byref(rect)):
        raise ctypes.WinError()
    width, height = rect.right, rect.bottom
    if width < 1 or height < 1:
        raise RuntimeError('Empty DOSBox client')
    dc = u.GetDC(hwnd)
    memory = bitmap = previous = None
    try:
        memory = g.CreateCompatibleDC(dc)
        bitmap = g.CreateCompatibleBitmap(dc, width, height)
        if not dc or not memory or not bitmap:
            raise ctypes.WinError()
        previous = g.SelectObject(memory, bitmap)
        if not u.PrintWindow(hwnd, memory, 1):  # PW_CLIENTONLY
            raise RuntimeError('DOSBox did not render through PrintWindow')
        g.SelectObject(memory, previous)
        previous = None
        header = Header(ctypes.sizeof(Header), width, -height, 1, 32)
        pixels = ctypes.create_string_buffer(width * height * 4)
        if g.GetDIBits(memory, bitmap, 0, height, pixels, ctypes.byref(header), 0) != height:
            raise ctypes.WinError()
        return Image.frombytes('RGB', (width, height), pixels.raw, 'raw', 'BGRX')
    finally:
        if previous:
            g.SelectObject(memory, previous)
        if bitmap:
            g.DeleteObject(bitmap)
        if memory:
            g.DeleteDC(memory)
        if dc:
            u.ReleaseDC(hwnd, dc)
