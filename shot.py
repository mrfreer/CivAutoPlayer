"""Debug tool: optionally send keys to DOSBox, then save a 320x200 capture.

    python shot.py out.png [key ...]      e.g. python shot.py s.png enter kp8
"""
import sys
import time

import winio

hwnd = winio.find_dosbox()
if not hwnd:
    sys.exit("DOSBox window not found")
if not winio.focus(hwnd):
    sys.exit("could not focus DOSBox")
for k in sys.argv[2:]:
    if k.startswith("wait"):
        time.sleep(float(k[4:]))
    else:
        winio.key(k)
        time.sleep(0.3)
time.sleep(0.5)
img = winio.capture(hwnd)
img.resize((960, 600), 0).save(sys.argv[1])
print("saved", sys.argv[1], winio.client_rect(hwnd))
