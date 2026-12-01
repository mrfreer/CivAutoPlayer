"""Manual play helper: list our cities and units (map coordinates)."""
import gamestate
import terrain as T
import winio

gs = gamestate.GameState(winio.find_dosbox())
gs.locate()
s = gs.snapshot()
w = T.read_map(gs)
me = s.civ_id("Romans")
print("year", s.year, "gold", s.gold(me), s.government(me))
for c in s.cities(me):
    print(f"  {c['name']:10s} {(c['x'], c['y'])} size {c['size']} prod {c['production']} "
          f"shields {c['shields']} food {c['food']}")
for u in s.units(me):
    flags = " ".join(f for f in ("fortified", "busy", "sentry") if u[f])
    print(f"  #{u['id']:<3d}{u['type']:9s} {(u['x'], u['y'])} moves {u['moves']:.0f} {flags} "
          f"{T.NAMES.get(w.terrain(u['x'], u['y']))}")
print("enemies near our cities:")
ours = s.cities(me)
for u in s.units():
    if u["civ"] == me:
        continue
    d = min((T.dist((u["x"], u["y"]), (c["x"], c["y"])) for c in ours), default=99)
    if d <= 8:
        print(f"  {s.civ_name(u['civ'])} {u['type']} at {(u['x'], u['y'])}, {d} from our nearest city")
