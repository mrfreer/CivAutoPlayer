"""Debug tool: print the live game state read from DOSBox memory."""
import time

import gamestate
import winio

h = winio.find_dosbox()
gs = gamestate.GameState(h)
t = time.time()
hits = gs.locate()
print("found game data at", [hex(x) for x in hits], f"in {time.time() - t:.1f}s")
s = gs.snapshot()
if s is None:
    raise SystemExit("game state not found")
for c in range(8):
    print(f"  civ {c}: {s.civ_name(c):12s} gold {s.gold(c):5d} "
          f"{s.government(c)!s:10s} tax {s.tax_rate(c)}% sci {s.science_rate(c)}% "
          f"cities {s.city_count(c)}")
me = s.civ_id("Romans")
print("our civ id:", me)
for other in range(1, 8):
    if other != me:
        d = s.diplomacy(me, other)
        if any(d.values()):
            print(f"  diplomacy with {s.civ_name(other)}: {d}")
for c in s.cities():
    print(f"  city {c['name']:12s} owner {s.civ_name(c['owner']):10s} at ({c['x']},{c['y']}) "
          f"size {c['size']} prod {c['production']} shields {c['shields']}")
print("unit types:", [s.unit_type(k)["name"] for k in range(28)])
for u in s.units():
    print(f"  {s.civ_name(u['civ']):10s} {u['type']:10s} at ({u['x']},{u['y']}) "
          f"{'fortified' if u['fortified'] else ''}")
