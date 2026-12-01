"""Manual play helper: optional click/keys, then save a screenshot.

    python play.py out.png [click:X,Y] [key ...] [waitN]
X,Y are in Civ's 320x200 screen coordinates.
"""
import sys
import time

import winio

hwnd = winio.find_dosbox()
if not hwnd or not winio.focus(hwnd):
    sys.exit("DOSBox not available")
for a in sys.argv[2:]:
    if a.startswith("wait"):
        time.sleep(float(a[4:]))
    elif a.startswith("click:"):
        x, y = map(int, a[6:].split(","))
        winio.click(hwnd, x, y)
        time.sleep(0.4)
    else:
        winio.key(a)
        time.sleep(0.3)
time.sleep(0.6)
winio.capture(hwnd).resize((960, 600), 0).save(sys.argv[1])
print("ok")
