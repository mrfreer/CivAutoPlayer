"""Manual play helper: press Enter through quiet end-of-turns, stopping as
soon as a unit needs orders or anything else shows up. Saves a screenshot.

    python turns.py out.png [max_turns]
"""
import sys
import time

import civbot
import menus
import winio

hwnd = winio.find_dosbox()
if not hwnd or not winio.focus(hwnd):
    sys.exit("DOSBox not available")
limit = int(sys.argv[2]) if len(sys.argv) > 2 else 10
done = 0
while done < limit:
    f = civbot.Frame(winio.capture(hwnd))
    if f.has_popup() and any(menus.find_text(f, w, ink=(235, 235, 235)) for w in
                             ("Travelers", "Defense Minister", "Domestic Advisor")):
        winio.key("space")            # news only: nothing to decide
        time.sleep(1.5)
        continue
    if not f.is_map_view() and f.is_bordered_page() and             not menus.find_text(f, "QUIZ") and not menus.find_text(f, "pictured"):
        winio.key("esc")              # encyclopedia page about a wonder
        time.sleep(1.5)
        continue
    if not (f.is_map_view() and not f.has_popup() and f.end_of_turn()):
        break
    winio.key("enter")
    done += 1
    time.sleep(2.0)
time.sleep(0.5)
winio.capture(hwnd).resize((960, 600), 0).save(sys.argv[1])
print("turns ended:", done)
