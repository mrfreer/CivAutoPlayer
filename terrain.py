"""The world map: terrain and improvements of every square, from memory.

Civ keeps its map as a 320x200 'picture' made of 80x50 layers (the same
picture a CIVILn.MAP save file holds). In DOSBox's memory it sits at a
fixed offset from the civ-name table:

  layer at (0, 0)    terrain type of each square
  layer at (80, 0)   continent / ocean number
  layer at (0, 100)  improvements: 1 city, 2 irrigation, 4 mine, 8 road

Coordinates are map squares: x 0-79 (wraps east-west), y 0-49.
"""
import gamestate

MAP_PAGE = 0x2F5B7          # offset of the map page from the anchor
PAGE_W = 320
W, H = 80, 50

OCEAN, FOREST, SWAMP, PLAINS, TUNDRA, RIVER, GRASSLAND, JUNGLE, HILLS, \
    MOUNTAINS, DESERT, ARCTIC = 1, 2, 3, 6, 7, 9, 10, 11, 12, 13, 14, 15
NAMES = {OCEAN: "Ocean", FOREST: "Forest", SWAMP: "Swamp", PLAINS: "Plains",
         TUNDRA: "Tundra", RIVER: "River", GRASSLAND: "Grassland",
         JUNGLE: "Jungle", HILLS: "Hills", MOUNTAINS: "Mountains",
         DESERT: "Desert", ARCTIC: "Arctic"}

CITY, IRRIGATION, MINE, ROAD = 1, 2, 4, 8

# Base yield (food, shields, trade) per terrain, from the Civilopedia.
YIELD = {OCEAN: (1, 0, 2), FOREST: (1, 2, 0), SWAMP: (1, 0, 0),
         PLAINS: (1, 1, 0), TUNDRA: (1, 0, 0), RIVER: (2, 0, 1),
         GRASSLAND: (2, 0, 0), JUNGLE: (1, 0, 0), HILLS: (1, 0, 0),
         MOUNTAINS: (0, 1, 0), DESERT: (0, 1, 0), ARCTIC: (0, 0, 0)}
IRRIGATE_FOOD = {DESERT: 1, GRASSLAND: 1, HILLS: 1, PLAINS: 1, RIVER: 1}
MINE_SHIELDS = {HILLS: 3, MOUNTAINS: 1, DESERT: 1}
ROAD_TRADE = {DESERT: 1, GRASSLAND: 1, PLAINS: 1}
# Settlers' working time in turns (one Settlers, roughly).
WORK_TURNS = {"irrigate": 5, "mine": 10, "road": 2}

ORTHOGONAL = [(0, -1), (1, 0), (0, 1), (-1, 0)]


class WorldMap:
    def __init__(self, raw):
        self.raw = raw                       # the 320x200 page, 1 byte/pixel

    def _layer(self, qx, qy, x, y):
        return self.raw[(qy + y) * PAGE_W + qx + (x % W)]

    def terrain(self, x, y):
        return self._layer(0, 0, x, y) if 0 <= y < H else None

    def improvements(self, x, y):
        return self._layer(0, 100, x, y) if 0 <= y < H else 0

    def continent(self, x, y):
        return self._layer(80, 0, x, y) if 0 <= y < H else None

    def is_land(self, x, y):
        t = self.terrain(x, y)
        return t not in (None, OCEAN)

    def has(self, x, y, flag):
        return bool(self.improvements(x, y) & flag)

    def water_access(self, x, y):
        """Irrigation needs water next to the square (north/south/east/west):
        ocean, river, or an irrigated non-city square (ERROR.TXT *NOWATER)."""
        if self.terrain(x, y) == RIVER:
            return True
        for dx, dy in ORTHOGONAL:
            nx, ny = x + dx, y + dy
            t = self.terrain(nx, ny)
            if t in (OCEAN, RIVER) or (t and self.has(nx, ny, IRRIGATION) and not self.has(nx,ny,CITY)):
                return True
        return False

    def yield_of(self, x, y, despotism=True):
        """(food, shields, trade) of a square with its current improvements.
        Despotism takes 1 off any value above 2."""
        t = self.terrain(x, y)
        if t not in YIELD:
            return (0, 0, 0)
        f, s, tr = YIELD[t]
        imp = self.improvements(x, y)
        if imp & IRRIGATION:
            f += IRRIGATE_FOOD.get(t, 0)
        if imp & MINE:
            s += MINE_SHIELDS.get(t, 0)
        if imp & (ROAD | CITY):
            tr += ROAD_TRADE.get(t, 0)
        if despotism:
            f, s, tr = (v - 1 if v > 2 else v for v in (f, s, tr))
        return (f, s, tr)


def read_map(state):
    """WorldMap from a gamestate.GameState (None if it can't be read)."""
    if state.anchor is None and not state.locate():
        return None
    raw = gamestate.read(state.handle, state.anchor + MAP_PAGE, PAGE_W * 200)
    if not raw or len(raw) < PAGE_W * 200:
        return None
    return WorldMap(raw)


def dist(a, b):
    dx = abs(a[0] - b[0]) % W
    return max(min(dx, W - dx), abs(a[1] - b[1]))


def city_radius(cx, cy):
    """The 20 squares a city can work (5x5 minus corners and centre)."""
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            if (dx, dy) != (0, 0) and abs(dx) + abs(dy) < 4:
                yield ((cx + dx) % W, cy + dy)


def reachable(world, start, limit=12, blocked=()):
    """Land squares connected to `start` by land (8 directions), within
    `limit` squares. (Memory's 'continent' layer is not reliable.)"""
    blocked = set(blocked)
    seen = {start}
    todo = [start]
    while todo:
        x, y = todo.pop()
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                n = ((x + dx) % W, y + dy)
                if n in seen or n in blocked or not (0 <= n[1] < H) or dist(n, start) > limit:
                    continue
                if world.is_land(*n):
                    seen.add(n)
                    todo.append(n)
    return seen
