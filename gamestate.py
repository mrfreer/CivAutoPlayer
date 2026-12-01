"""Read Civilization's live game state straight out of DOSBox's memory.

While Civ runs, its whole game state sits in memory with the same layout
as a CIVILn.SVE save file (documented by the CivFanatics community:
forums.civfanatics.com/threads/sve-file-format.493581). This module finds
that block inside the DOSBox process and decodes it.

It only ever READS memory - it never writes - so it can't damage a game.
"""
import ctypes
import ctypes.wintypes as wt
import struct
import hashlib
import turn_accounting

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
user32 = ctypes.windll.user32

PROCESS_VM_READ = 0x0010
PROCESS_QUERY_INFORMATION = 0x0400
MEM_COMMIT = 0x1000
PAGE_READABLE = {0x02, 0x04, 0x08, 0x20, 0x40, 0x80}

SVE_SIZE = 37856
MAP_W, MAP_H = 80, 50

GOVERNMENTS = ["Anarchy", "Despotism", "Monarchy", "Communism", "Republic",
               "Democracy"]

UNIT_TABLE = 8968          # 28 unit-type records x 34 bytes (name first)
SELECTION_LAYOUT_VERSION='dos_selection_crosschecked_20261023_v1'
# Immutable unit/technology tables from the shipped game, verified in two
# civilizations. Unknown layouts retain the existing visual matcher.
SELECTION_TABLE_SHA256='e7e6735ac8aa4ed68e6a21d97606fb4594cc982e7e223a250a3284e2c5d6aa3c'


class MEMORY_BASIC_INFORMATION(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_void_p),
                ("AllocationBase", ctypes.c_void_p),
                ("AllocationProtect", wt.DWORD),
                ("PartitionId", wt.WORD),
                ("RegionSize", ctypes.c_size_t),
                ("State", wt.DWORD),
                ("Protect", wt.DWORD),
                ("Type", wt.DWORD)]


def open_process(hwnd):
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    h = kernel32.OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION,
                             False, pid.value)
    if not h:
        raise OSError("couldn't open the DOSBox process for reading")
    return h


def read(handle, addr, size):
    buf = ctypes.create_string_buffer(size)
    got = ctypes.c_size_t()
    if not kernel32.ReadProcessMemory(handle, ctypes.c_void_p(addr), buf, size,
                                      ctypes.byref(got)):
        return None
    return buf.raw[:got.value]


def regions(handle):
    mbi = MEMORY_BASIC_INFORMATION()
    addr = 0
    while kernel32.VirtualQueryEx(handle, ctypes.c_void_p(addr), ctypes.byref(mbi),
                                  ctypes.sizeof(mbi)):
        base = mbi.BaseAddress or 0
        if mbi.State == MEM_COMMIT and mbi.Protect in PAGE_READABLE \
                and mbi.RegionSize < 512 * 1024 * 1024:
            yield base, mbi.RegionSize
        addr = base + mbi.RegionSize
        if addr >= 0x7FFFFFFFFFFF:
            break


# In memory the game data isn't one contiguous block like a save file.
# These are each field's position relative to the civ-name table (the
# anchor), worked out by comparing a save (CIVIL0.SVE) with a memory
# snapshot taken at the same moment.
LAYOUT = {
    "civ_names": (0x0, 96),
    "treasury": (0xB06D, 16),
    "research_progress": (0x6C83, 16),
    "advances": (0xE25F, 80),
    "government": (0xDD93, 16),
    "diplomacy": (0xE32F, 128),
    "city_counts": (0x69FD, 16),
    "unit_counts": (0x6A0D, 16),
    "tax_rate": (0xDDA5, 16),
    "science_rate": (0xB0A7, 16),
    "year": (0xB0B7, 2),
    "cities": (0x6F83, 3584),
    "unit_types": (0xFC1, 952),
    "units": (0x806B, 12288),
    "turn_counter": (0x8069, 2), # verified against save header offset 0 and live progression
    "tech_table": (0x371, 67 * 22),   # name[20], prerequisite ids[2]
    "visibility": (-0x3319, 4000),
    "city_names": (-0x5139, 3328),
    "selected_civ_and_unit": (0xEEA5, 4),
    "selected_unit_cursor": (0xEED1, 2),
}
SPAN_LO = min(o for o, n in LAYOUT.values())
SPAN_HI = max(o + n for o, n in LAYOUT.values())


def find_anchor(handle):
    """Find the live civ-name table: 'Barbarians ' then 7 more 12-byte
    names, inside DOSBox's emulated RAM (the big region)."""
    hits = []
    for base, size in regions(handle):
        if size < 4 * 1024 * 1024:
            continue
        data = read(handle, base, size)
        if not data:
            continue
        i = data.find(b"Barbarians ")
        while i != -1:
            names = [data[i + 12 * k:i + 12 * k + 12] for k in range(8)]
            if all(n[:1].isalpha() for n in names):
                hits.append(base + i)
            i = data.find(b"Barbarians ", i + 1)
    return hits


_SPELL = {"mapmaking": "Map Making", "railroad": "Railroad",
          "superconductor": "Superconductor", "genetic engineering": "Genetic Eng"}


def _canon_tech(name):
    """The game's spelling -> the spelling used in menus/strategy."""
    return _SPELL.get(name.lower(), name)


class Snapshot:
    """One read of the game data, decoded on demand. Field offsets in the
    methods below are relative to each field's start (see LAYOUT)."""

    def __init__(self, raw, type_cache=None, dead=None, unit_seen=None):
        self.raw = raw            # bytes from anchor+SPAN_LO .. anchor+SPAN_HI
        # Civ writes 255 into the type byte of units standing in a city
        # (it restores them only while that city's screen is open), so the
        # last type seen for each slot is remembered by GameState.
        self.type_cache = type_cache if type_cache is not None else {}
        self.dead = dead if dead is not None else set()
        self.unit_seen = unit_seen if unit_seen is not None else {}

    def field(self, name):
        off, size = LAYOUT[name]
        return self.raw[off - SPAN_LO:off - SPAN_LO + size]

    def short(self, name, i=0):
        return struct.unpack_from("<h", self.field(name), 2 * i)[0]

    def selection_signature(self):
        """Version-gated selector bytes, including disagreement/transitions."""
        tables=self.field('unit_types')+self.field('tech_table')
        if hashlib.sha256(tables).hexdigest()!=SELECTION_TABLE_SHA256:return None
        return self.field('selected_civ_and_unit')+self.field('selected_unit_cursor')

    def selected_unit_id(self,civ):
        """Correlated map selectors must agree; UI/roster checks remain required."""
        signature=self.selection_signature()
        if signature is None or len(signature)!=6:return None
        owner,displayed,cursor=struct.unpack('<hhh',signature)
        if owner!=civ or civ not in range(1,8) or displayed!=cursor or not 0<=displayed<128:return None
        return displayed

    def selection_diagnostics(self,civ):
        """Read-only rejection evidence; never substitutes a guessed selector."""
        signature=self.selection_signature()
        result=dict(expected_civ=civ,layout_version=SELECTION_LAYOUT_VERSION,
                    layout_verified=signature is not None)
        raw=self.field('selected_civ_and_unit')+self.field('selected_unit_cursor')
        result['raw_selector_hex']=raw.hex()
        if len(raw)==6:
            owner,displayed,cursor=struct.unpack('<hhh',raw)
            result.update(owner=owner,displayed=displayed,cursor=cursor,
                owner_in_range=0<=owner<8,selectors_agree=displayed==cursor,
                displayed_in_range=0<=displayed<128)
        if signature is None:reason='unsupported_layout'
        elif len(signature)!=6:reason='incomplete_selector'
        elif civ not in range(1,8):reason='invalid_expected_civilization'
        elif not 0<=owner<8:reason='invalid_selector_owner'
        elif owner!=civ:reason='different_civilization_selected'
        elif displayed!=cursor:reason='selectors_disagree'
        elif not 0<=displayed<128:reason='invalid_unit_slot'
        else:reason='verified'
        result['reason']=reason
        result['selected_unit_id']=self.selected_unit_id(civ)
        return result

    @property
    def year(self):
        return self.short("year")

    @property
    def native_turn(self):
        # Unknown layouts or a torn year/counter read must not drive inputs.
        tables=self.field('unit_types')+self.field('tech_table')
        if hashlib.sha256(tables).hexdigest()!=SELECTION_TABLE_SHA256:return None
        data=self.field('turn_counter')
        if len(data)!=2:return None
        turn=struct.unpack('<H',data)[0]
        return turn if turn_accounting.year_at(turn)==self.year else None

    # -- per-civ globals (civ 0 = barbarians, 1-7 = civilizations)
    def civ_name(self, civ):
        n = self.field("civ_names")[12 * civ:12 * civ + 12]
        return n.split(b"\x00")[0].decode("ascii", "replace").strip()

    def civ_id(self, name):
        for c in range(8):
            if self.civ_name(c).rstrip("s") == name.rstrip("s"):
                return c
        return None

    def gold(self, civ):
        return self.short("treasury", civ)

    def government(self, civ):
        g = self.short("government", civ)
        return GOVERNMENTS[g] if 0 <= g < len(GOVERNMENTS) else g

    def tax_rate(self, civ):
        return 10 * self.short("tax_rate", civ)

    def science_rate(self, civ):
        return 10 * self.short("science_rate", civ)

    def city_count(self, civ):
        return self.short("city_counts", civ)

    def diplomacy(self, civ, other):
        flags = struct.unpack_from("<H", self.field("diplomacy"), 16 * civ + 2 * other)[0]
        return {"war": bool(flags & 1), "peace": bool(flags & 2),
                "embassy": bool(flags & 0x40)}

    def tech_names(self):
        """Technology names in the game's own numbering (not alphabetical)."""
        t = self.field("tech_table")
        names = [t[22 * i:22 * i + 20].split(b"\x00")[0].decode("ascii", "replace")
                 for i in range(67)]
        return [_canon_tech(n) for n in names]

    def techs(self, civ):
        """Names of the technologies `civ` knows."""
        return [n for i, n in enumerate(self.tech_names()) if self.knows(civ, i)]

    def knows(self, civ, tech_id):
        word = struct.unpack_from("<H", self.field("advances"),
                                  10 * civ + 2 * (tech_id // 16))[0]
        return bool(word & (1 << (tech_id % 16)))

    def explored(self, civ, x, y):
        """Has `civ` seen map square (x, y)? (one bit per civ)"""
        return bool(self.field("visibility")[x * MAP_H + y] & (1 << civ))

    # -- cities
    def cities(self, owner=None):
        out = []
        data = self.field("cities")
        for i in range(128):
            r = data[28 * i:28 * i + 28]
            x, y, flags, size = r[4], r[5], r[6], r[7]
            if x == 0xFF or size == 0 or (owner is not None and r[11] != owner):
                continue
            out.append({
                "id": i, "x": x, "y": y, "size": size, "owner": r[11],
                "production": r[9], "disorder": bool(flags & 1),
                "coastal": bool(flags & 2),
                "food": struct.unpack_from("<h", r, 12)[0],
                "shields": struct.unpack_from("<h", r, 14)[0],
                "buildings": int.from_bytes(r[0:3], "little"),
                "name": self.city_name(r[22]),
            })
        return out

    def city_name(self, name_id):
        n = self.field("city_names")[13 * name_id:13 * name_id + 13]
        return n.split(b"\x00")[0].decode("ascii", "replace").strip()

    # -- units
    def unit_type(self, kind):
        """Unit-type name and stats, from the game's own table."""
        r = self.field("unit_types")[34 * kind:34 * kind + 34]
        name = r[0:12].split(b"\x00")[0].decode("ascii", "replace").strip()
        moves, attack, defence = (struct.unpack_from("<h", r, k)[0]
                                  for k in (16, 20, 22))
        return {"name": name, "moves": moves, "attack": attack,
                "defence": defence, "role": struct.unpack_from("<h", r, 30)[0]}

    def units(self, civ=None):
        out = []
        data = self.field("units")
        civs = range(8) if civ is None else [civ]
        native = self.native_turn
        owners = {(c['x'], c['y']): c['owner'] for c in self.cities()}
        for c in civs:
            for i in range(128):
                r = data[(c * 128 + i) * 12:(c * 128 + i) * 12 + 12]
                kind = r[3]
                cached = kind == 0xFF
                if r[1] == 0 and r[2] == 0:
                    continue                 # empty slot (or game not started)
                if kind == 0xFF:
                    known = self.type_cache.get((c, i))
                    # A former city's hidden slots cannot establish surviving
                    # friendly troops after its ownership changes.
                    if owners.get((r[1], r[2])) != c:
                        self.type_cache.pop((c, i), None)
                        self.unit_seen.pop((c, i), None)
                        continue
                    if not known or known[1:] != (r[1], r[2]) or                             (c, i, r[1], r[2]) in self.dead:
                        continue             # empty slot or a dead unit
                    kind = known[0]          # a unit hidden inside a city
                elif kind < 28:
                    self.type_cache[(c, i)] = (kind, r[1], r[2])
                    self.unit_seen[(c, i)] = native
                    self.dead.discard((c, i, r[1], r[2]))
                if kind >= 28:
                    continue
                t = self.unit_type(kind)
                out.append({
                    "civ": c, "id": i, "type": t["name"], "attack": t["attack"],
                    "defence": t["defence"], "x": r[1], "y": r[2],
                    "moves": r[4] / 3, "fortified": bool(r[0] & 0x08),
                    "busy": bool(r[0] & 0xC2),   # settlers terraforming
                    "sentry": bool(r[0] & 0x01), "veteran": bool(r[0] & 0x20),
                    "home": r[11],
                    "identity_source": 'cached_city_type' if cached else 'memory_type',
                    "identity_last_seen_native": self.unit_seen.get((c, i)),
                    "identity_age_turns": (native-self.unit_seen[(c, i)]
                        if native is not None and self.unit_seen.get((c, i)) is not None else None),
                })
        return out


class GameState:
    """Keeps a handle on DOSBox and re-reads the game data on demand."""

    def __init__(self, hwnd):
        self.handle = open_process(hwnd)
        self.anchor = None
        self.type_cache = {}   # (civ, slot) -> (type, x, y) last seen
        self.unit_seen = {}
        self.dead = set()      # (civ, slot, x, y) confirmed gone

    def locate(self):
        hits = find_anchor(self.handle)
        new = hits[0] if hits else None
        if new != self.anchor:
            self.type_cache.clear()      # different game: forget old units
            self.unit_seen.clear()
            self.dead.clear()
        self.anchor = new
        return hits

    def snapshot(self):
        if self.anchor is None and not self.locate():
            return None
        raw = read(self.handle, self.anchor + SPAN_LO, SPAN_HI - SPAN_LO)
        if not raw or not raw[-SPAN_LO:-SPAN_LO + 11] == b"Barbarians ":
            self.anchor = None            # game restarted: search again
            return None
        return Snapshot(raw, self.type_cache, self.dead, self.unit_seen)

    def confirm_city_units(self, x, y):
        """Call while a city screen is open: memory is accurate for that
        city now, so units at (x, y) still marked 255 are really gone."""
        s = self.snapshot()
        if s is None:
            return
        data = s.field("units")
        for c in range(8):
            for i in range(128):
                r = data[(c * 128 + i) * 12:(c * 128 + i) * 12 + 12]
                if (r[1], r[2]) != (x, y):
                    continue
                if r[3] == 0xFF:
                    self.dead.add((c, i, x, y))
                    self.unit_seen.pop((c, i), None)
                elif r[3] < 28:
                    self.type_cache[(c, i)] = (r[3], x, y)
                    self.unit_seen[(c, i)] = s.native_turn
                    self.dead.discard((c, i, x, y))
