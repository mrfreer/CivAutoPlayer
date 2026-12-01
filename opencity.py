"""Manual play helper: open a city's production menu via GAME > FindCity.

    python opencity.py out.png CityName [change]
"""
import sys
import time

import civbot
import menus
import winio

hwnd = winio.find_dosbox()
if not hwnd or not winio.focus(hwnd):
    sys.exit("DOSBox not available")
for attempt in range(3):
    winio.key("g", mods=["alt"])
    time.sleep(1.0)
    hit = menus.find_text(civbot.Frame(winio.capture(hwnd)), "FindCity", x0=20, x1=105, y1=100)
    if hit:
        break
    winio.key("esc")
    time.sleep(0.4)
else:
    sys.exit("GAME menu didn't open")
winio.click(hwnd, hit[1], hit[0] + 3)
time.sleep(0.8)
winio.type_text(sys.argv[2])
winio.key("enter")
time.sleep(1.2)
winio.click(hwnd, civbot.MAP_X + civbot.TILE * 7 + 8, civbot.MAP_Y + civbot.TILE * 6 + 8)
time.sleep(1.5)
if len(sys.argv) > 3:
    winio.click(hwnd, *civbot.CHANGE_BUTTON)
    time.sleep(1.5)
winio.capture(hwnd).resize((960, 600), 0).save(sys.argv[1])
print("ok")
