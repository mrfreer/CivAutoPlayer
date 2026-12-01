"""A turn-by-turn record of the game, from memory, to see how games are lost.

Each new turn the current snapshot is compared with the previous one:
cities founded or lost (and who took them, what defended them and which
enemy units stood nearby), units lost, and wars/treaties changing. When
our last city falls ("Caesar will return!") a report is written to
logs/game_report.txt.
"""
import os
import time

NON_COMBAT = ("Settlers", "Diplomat", "Caravan")


def _dist(a, b):
    dx = abs(a[0] - b[0]) % 80
    return max(min(dx, 80 - dx), abs(a[1] - b[1]))


class Chronicle:
    def __init__(self, log_dir, log):
        self.log_dir = log_dir
        self.log = log                     # function that prints a line
        self.prev = None
        self.me = None
        self.events = []
        self.timeline = []                 # (year, cities, army, enemy army)
        self.reported = False

    def note(self, year, text):
        line = f"{self._year(year)}: {text}"
        self.events.append(line)
        self.log("  CHRONICLE " + line)

    @staticmethod
    def _year(y):
        return f"{-y} BC" if y < 0 else f"{y} AD"

    def update(self, s, me):
        """Call once per turn with a fresh snapshot and our civ number."""
        if s is None or me is None:
            return
        self.me = me
        my_cities = {c["id"]: c for c in s.cities(me)}
        army = [u for u in s.units(me) if u["type"] not in NON_COMBAT]
        enemies = [u for u in s.units() if u["civ"] != me and u["attack"] > 0
                   and u["type"] not in NON_COMBAT]
        self.timeline.append((s.year, len(my_cities), len(army), len(enemies)))
        p = self.prev
        if p is not None:
            old = {c["id"]: c for c in p.cities(me)}
            for cid, c in my_cities.items():
                if cid not in old:
                    self.note(s.year, f"founded or took {c['name']}")
            for cid, c in old.items():
                if cid in my_cities:
                    continue
                now = next((x for x in s.cities() if x["id"] == cid), None)
                taker = s.civ_name(now["owner"]) if now else "nobody (destroyed)"
                defenders = [u["type"] + ("*" if u["fortified"] else "")
                             for u in p.units(me)
                             if (u["x"], u["y"]) == (c["x"], c["y"])
                             and u["type"] not in NON_COMBAT]
                attackers = sorted({f"{p.civ_name(u['civ'])} {u['type']}"
                                    for u in p.units() if u["civ"] != me
                                    and u["attack"] > 0
                                    and _dist((u["x"], u["y"]), (c["x"], c["y"])) <= 2})
                self.note(s.year, f"LOST {c['name']} (size {c['size']}) to {taker}; "
                                  f"defenders last turn: {defenders or 'NONE'}; "
                                  f"enemy units nearby: {attackers or 'none seen'}")
            now_ids = {(u["id"], u["type"]) for u in s.units(me)}
            names = {c["id"]: c["name"] for c in p.cities()}
            gone = [u for u in p.units(me) if (u["id"], u["type"]) not in now_ids]
            for u in gone:
                at = next((c["name"] for c in p.cities()
                           if (c["x"], c["y"]) == (u["x"], u["y"])), None)
                home = names.get(u["home"], "none")
                foes = sorted({f"{p.civ_name(e['civ'])} {e['type']}" for e in p.units()
                               if e["civ"] != me and e["attack"] > 0
                               and _dist((e["x"], e["y"]), (u["x"], u["y"])) <= 1})
                hc = next((c for c in p.cities() if c["id"] == u["home"]), None)
                self.note(s.year, f"lost {u['type']} at {(u['x'], u['y'])}"
                                  f"{' in ' + at if at else ' in the field'}, home {home}"
                                  f"{' (size %d, food %d)' % (hc['size'], hc['food']) if hc else ''}"
                                  f"; enemies adjacent: {foes or 'none'}")
            for c in range(1, 8):
                if c == me:
                    continue
                a, b = p.diplomacy(me, c), s.diplomacy(me, c)
                if a["peace"] and not b["peace"]:
                    self.note(s.year, f"peace with the {s.civ_name(c)} ended")
                elif b["peace"] and not a["peace"]:
                    self.note(s.year, f"peace treaty with the {s.civ_name(c)}")
        if not my_cities and p is not None and p.cities(me) and not self.reported:
            self.note(s.year, "no cities recorded - defeat requires separate confirmation")
            self.write_report(s)
        self.prev = s

    def write_report(self, s=None):
        self.reported = True
        os.makedirs(self.log_dir, exist_ok=True)
        path = os.path.join(self.log_dir, "game_report.txt")
        with open(path, "a") as f:
            f.write(f"\n===== Game report, written {time.strftime('%Y-%m-%d %H:%M')} =====\n")
            f.write("Year      cities  our army  enemy army (all civs)\n")
            for y, n, a, e in self.timeline[::5]:
                f.write(f"{self._year(y):9s} {n:6d} {a:9d} {e:11d}\n")
            f.write("\nEvents:\n")
            for e in self.events:
                f.write("  " + e + "\n")
        self.log(f"  game report written to {path}")
