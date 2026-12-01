"""Choose where Settlers found new cities - hard spacing rules.

Rules (map squares, counted like Civ moves, so diagonals count as 1):

* A new city is NEVER founded within MIN_DIST squares of any existing city
  (ours or anyone else's). The user's minimum center distance is 4,
  including diagonal and wrapped distances; some work-area overlap is allowed.
* It should stay close to the empire: at most MAX_FROM_OURS squares from
  our nearest city, preferring 4-5.
* The centre square must be good city land: Grassland, Plains, River or
  Hills (Hills: +50% defence), Desert only on a river.
* Among valid sites the best one is chosen by what the city's work area
  produces (food counts most), with bonuses for coast (harbour, ships) and
  rivers, minus the walk to get there.
"""
import terrain as T

MIN_DIST = 4
MAX_FROM_OURS = 7
SEARCH = 10                     # how far from the Settlers we look

CENTRE_OK = {T.GRASSLAND, T.PLAINS, T.RIVER, T.HILLS}


def _ring_dist(a, b):
    return T.dist(a, b)


def valid(world, sq, all_cities, our_cities):
    return rejection_reason(world, sq, all_cities, our_cities) is None


def rejection_reason(world, sq, all_cities, our_cities):
    """Explain a hard rejection; ordinary usable land needs no score threshold."""
    x, y = sq
    if not (2 <= y <= 47) or not world.is_land(x, y):
        return 'polar_edge_or_water'
    if world.terrain(x, y) not in CENTRE_OK:
        return 'unsuitable_center_terrain'
    if any(_ring_dist(sq, (c["x"], c["y"])) < MIN_DIST for c in all_cities):
        return 'city_spacing'
    if our_cities and min(_ring_dist(sq, (c["x"], c["y"])) for c in our_cities) > MAX_FROM_OURS:
        return 'too_far_from_empire'
    return None


def audit_nearby(world, all_cities, our_cities):
    """Diagnostic snapshot of the same hard rules and land connectivity."""
    from collections import Counter
    reachable=set()
    candidates=set()
    for c in our_cities:
        start=(c['x'],c['y'])
        reachable.update(T.reachable(world,start,SEARCH))
        candidates.update(((start[0]+dx)%T.W,start[1]+dy)
                          for dx in range(-SEARCH,SEARCH+1)
                          for dy in range(-SEARCH,SEARCH+1) if 0<=start[1]+dy<T.H)
    counts=Counter(); accepted=[]
    for sq in sorted(candidates):
        reason=rejection_reason(world,sq,all_cities,our_cities)
        if reason is None and sq not in reachable:reason='not_land_reachable'
        counts[reason or 'eligible']+=1
        if reason is None:
            accepted.append(dict(location=sq,terrain=T.NAMES.get(world.terrain(*sq)),
                nearest_city_distance=min(T.dist(sq,(c['x'],c['y'])) for c in all_cities)))
    return dict(min_city_distance=MIN_DIST,max_from_ours=MAX_FROM_OURS,
                rejection_counts=dict(counts),eligible_tiles=accepted,
                scope='diagnostic_memory; eligible tiles are not independent city sites')


def score(world, sq, our_cities, start):
    x, y = sq
    food = shields = trade = 0
    coast = False
    for wx, wy in T.city_radius(x, y):
        if not (0 <= wy < 50):
            continue
        f, s, t = world.yield_of(wx, wy, True)
        food, shields, trade = food + f, shields + s, trade + t
        if not world.is_land(wx, wy) and T.dist(sq, (wx, wy)) == 1:
            coast = True
    value = 2.0 * food + 1.0 * shields + 0.5 * trade
    centre = world.terrain(x, y)
    if centre == T.RIVER:
        value += 6
    if centre == T.HILLS:
        value += 4
    if coast:
        value += 6
    if our_cities:
        near = min(T.dist(sq, (c["x"], c["y"])) for c in our_cities)
        value -= 3 * abs(near - (MIN_DIST + .5))
    value -= 2.5 * T.dist(start, sq)          # walking costs turns
    return value


def best_site(world, start, all_cities, our_cities, taken=(), blocked=(), *, excluded=()):
    """Best (x, y) to found a city for Settlers standing at `start`, or None.
    `taken` = sites other Settlers are already heading for."""
    best = None
    sx, sy = start
    land = T.reachable(world, start, SEARCH, blocked)
    for dy in range(-SEARCH, SEARCH + 1):
        for dx in range(-SEARCH, SEARCH + 1):
            sq = ((sx + dx) % T.W, sy + dy)
            if not (0 <= sq[1] < 50):
                continue
            if sq in excluded or sq not in land or not valid(world, sq, all_cities, our_cities):
                continue
            if any(T.dist(sq, t) < MIN_DIST for t in taken):
                continue
            v = score(world, sq, our_cities, start)
            if best is None or v > best[0]:
                best = (v, sq)
    return best[1] if best else None
