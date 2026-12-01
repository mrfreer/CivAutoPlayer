"""Record what each diplomacy meeting actually did, from game memory.

The rival leader's text is in a font the bot can't read, so instead of
reading it we compare game-state snapshots taken before and after the
conversation: gold moved, treaties changed, advances changed hands. Each
meeting becomes one line in diplomacy_log.jsonl (machine-readable) and a
readable summary in the console log.
"""
import json
import os
import time


def _military(s, civ):
    return [u for u in s.units(civ)
            if u["type"] not in ("Settlers", "Diplomat", "Caravan")]


def _near(s, units, cities, dist=4):
    def d(a, b):
        dx = abs(a[0] - b[0])
        return max(min(dx, 80 - dx), abs(a[1] - b[1]))
    return [u for u in units
            if any(d((u["x"], u["y"]), (c["x"], c["y"])) <= dist for c in cities)]


def _tech_count(s, civ):
    return sum(s.knows(civ, t) for t in range(80))


def summarize(before, after, me, answers):
    """Diff two snapshots around one meeting -> dict describing it."""
    others = [c for c in range(1, 8) if c != me]
    # Who were we talking to? Whoever's treaty, gold or advances changed;
    # otherwise unknown (e.g. a refused offer leaves no trace).
    changed = []
    for c in others:
        if (before.diplomacy(me, c) != after.diplomacy(me, c) or
                before.gold(c) != after.gold(c) or
                _tech_count(before, c) != _tech_count(after, c)):
            changed.append(c)
    my_cities = after.cities(me)
    event = {
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "year": after.year,
        "answers": answers,
        "our_gold_change": after.gold(me) - before.gold(me),
        "our_advances_change": _tech_count(after, me) - _tech_count(before, me),
        "our_military": len(_military(after, me)),
        "our_cities": len(my_cities),
        "civs": [],
    }
    for c in changed or others:
        info = {
            "civ": after.civ_name(c),
            "treaty_before": before.diplomacy(me, c),
            "treaty_after": after.diplomacy(me, c),
            "gold_change": after.gold(c) - before.gold(c),
            "advances_change": _tech_count(after, c) - _tech_count(before, c),
            "military": len(_military(after, c)),
            "military_near_our_cities": len(_near(after, _military(after, c), my_cities)),
            "cities": after.city_count(c),
        }
        if changed or info["military_near_our_cities"]:
            event["civs"].append(info)
    return event


def describe(event):
    """One readable line for the console log."""
    parts = []
    g = event["our_gold_change"]
    if g < 0:
        parts.append(f"we paid {-g} gold")
    elif g > 0:
        parts.append(f"we received {g} gold")
    a = event["our_advances_change"]
    if a:
        parts.append(f"we {'gained' if a > 0 else 'lost'} {abs(a)} advance(s)")
    for c in event["civs"]:
        bits = [c["civ"]]
        if c["treaty_before"] != c["treaty_after"]:
            new = [k for k, v in c["treaty_after"].items() if v] or ["no treaty"]
            bits.append("now " + "/".join(new))
        if c["advances_change"]:
            bits.append(f"{c['advances_change']:+d} advance(s)")
        if c["gold_change"]:
            bits.append(f"{c['gold_change']:+d} gold")
        bits.append(f"army {c['military']} ({c['military_near_our_cities']} near us)")
        parts.append(", ".join(bits))
    parts.append(f"our army {event['our_military']} in {event['our_cities']} cities")
    return "; ".join(parts)


def write(event, log_dir):
    os.makedirs(log_dir, exist_ok=True)
    with open(os.path.join(log_dir, "diplomacy_log.jsonl"), "a") as f:
        f.write(json.dumps(event) + "\n")
