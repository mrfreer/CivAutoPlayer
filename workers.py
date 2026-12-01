"""Plan Settlers' terrain improvements: roads, irrigation and mines.

Each job is scored by what it adds to a city that works the square,
divided by the time it costs (walking there + working), so Settlers do the
most useful nearby job first. The rules follow Civ1:

* Irrigation: +1 food on Grassland, Plains, Desert, Hills, River. Needs
  water next to the square (ocean, river or another irrigated square).
* Mine: Hills +3 shields, Mountains/Desert +1.
* Road: +1 trade on Grassland, Plains, Desert (and faster movement).
* Despotism takes 1 off any yield above 2 - so irrigating Grassland or
  River (2 -> 3 food) is pointless until Monarchy; the scoring accounts
  for that automatically by comparing yields before and after.
"""
import terrain as T

# How much a point of each yield is worth to us.
VALUE = (2.0, 1.5, 1.0)          # food, shields, trade


def _gain(world, x, y, job, despotism):
    before = world.yield_of(x, y, despotism)
    flag = {"irrigate": T.IRRIGATION, "mine": T.MINE, "road": T.ROAD}[job]
    imp = world.improvements(x, y)
    # Irrigation and mining replace each other on a square.
    if job == "irrigate":
        new = (imp | T.IRRIGATION) & ~T.MINE
    elif job == "mine":
        new = (imp | T.MINE) & ~T.IRRIGATION
    else:
        new = imp | flag
    saved = world.raw
    page = bytearray(saved)
    page[(100 + y) * T.PAGE_W + (x % T.W)] = new
    world.raw = bytes(page)
    after = world.yield_of(x, y, despotism)
    world.raw = saved
    return sum(VALUE[i] * (after[i] - before[i]) for i in range(3))


def possible_jobs(world, x, y):
    t = world.terrain(x, y)
    imp = world.improvements(x, y)
    jobs = []
    if t in T.ROAD_TRADE and not imp & (T.ROAD | T.CITY):
        jobs.append("road")
    if t in T.IRRIGATE_FOOD and not imp & (T.IRRIGATION | T.CITY) \
            and world.water_access(x, y):
        jobs.append("irrigate")
    if t in T.MINE_SHIELDS and not imp & (T.MINE | T.CITY):
        jobs.append("mine")
    return jobs


def plan(world, settler, our_cities, despotism, taken=(), skip=(), blocked=()):
    """Best (score, (x, y), job) for a Settlers at settler=(x, y), or None.

    `taken` = squares other Settlers are already heading to;
    `skip`  = (square, job) pairs that turned out impossible.
    """
    best = None
    land = T.reachable(world, settler, 15, blocked)
    squares = set()
    for c in our_cities:
        squares.update(T.city_radius(c["x"], c["y"]))
    for sq in squares:
        if sq in taken or not world.is_land(*sq):
            continue
        if sq not in land:
            continue                         # can't walk there
        for job in possible_jobs(world, *sq):
            if (sq, job) in skip:
                continue
            gain = _gain(world, sq[0], sq[1], job, despotism)
            if gain <= 0:
                continue
            # Squares next to a city are almost always worked; ring 2 less so.
            near = min(T.dist(sq, (c["x"], c["y"])) for c in our_cities)
            gain *= 1.0 if near == 1 else 0.6
            cost = T.dist(settler, sq) + T.WORK_TURNS[job]
            score = gain / cost
            if best is None or score > best[0]:
                best = (score, sq, job)
    return best


def step_toward(src, dst):
    """(dx, dy) of one step from src toward dst on the wrapping map."""
    dx = (dst[0] - src[0]) % T.W
    if dx > T.W // 2:
        dx -= T.W
    dy = dst[1] - src[1]
    return ((dx > 0) - (dx < 0), (dy > 0) - (dy < 0))
