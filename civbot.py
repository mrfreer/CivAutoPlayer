"""Civilization (DOS, 474.05) auto-player.

Start Civ in DOSBox and get to the map (new game or loaded save), then run:

    python civbot.py              play until stopped
    python civbot.py --turns 50   stop after ~50 turns

Click any other window to pause; click back on DOSBox to resume.
Press F12 to stop. Ctrl+C in this console also stops it.
"""
import argparse
from pathlib import Path
import ctypes
import difflib
import hashlib
import inspect
import os
import random
import re
import subprocess
import sys
import time
from collections import Counter, deque

import numpy as np

import chronicle
import diplolog
import diplomacy
import movement
import unit_registry
import unit_roster
import unit_selection
import quick_selection
import unit_readiness
import berzerker
import worker_notice
import research_budget
import turn_accounting
import monarchy_trial
import confirmation_guard
import counterattack
import campaign
import bot_profiles
import surprise_attack
import expansion_trial
import expansion_policy
import project_safety
import exploration
import gamestate
import menus
import ocr
import production
import city_productivity
import military_production
import city_security
import notice_recovery
import exploration_director
import naval_exploration
import quiz
import brain
import huts
import sites
import strategist
import strategy
import terrain
import workers
import city_roads
import navigation
import experiments
import production_memory
import learned_defense
import defense_trial
import donor_safety
import winio
import scene_recognition

HERE = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(ocr.DATA_DIR, "logs")

# --- screen geometry (320x200 game pixels) ----------------------------------
MAP_X, MAP_Y, TILE = 80, 8, 16
COLS, ROWS = 15, 12
PANEL_X0, PANEL_X1 = 2, 78
UNIT_LINE_Y = 99          # first line of the active-unit block, 8px per line
PANEL_GREYS = {(138, 138, 142), (154, 154, 154)}
WALL_GREY = (138, 138, 142)
BLACK = (0, 0, 0)
CHANGE_BUTTON = (247, 110)   # city screen "CHANGE" production button

# Numpad keys by (dx, dy)
DIRS = {(-1, -1): "kp7", (0, -1): "kp8", (1, -1): "kp9",
        (-1, 0): "kp4", (1, 0): "kp6",
        (-1, 1): "kp1", (0, 1): "kp2", (1, 1): "kp3"}

UNIT_NAMES = [
    "Settlers", "Militia", "Phalanx", "Legion", "Chariot", "Knights",
    "Catapult", "Cannon", "Musketeers", "Riflemen", "Cavalry", "Mech. Inf.",
    "Armor", "Artillery", "Fighter", "Bomber", "Nuclear", "Trireme", "Sail",
    "Frigate", "Ironclad", "Cruiser", "Transport", "Battleship", "Carrier",
    "Submarine", "Diplomat", "Caravan",
]
TERRAIN_WORDS = ["(" + w + ")" for w in (
    "Grassland", "Plains", "Hills", "Forest", "Jungle", "Swamp", "Desert",
    "Tundra", "Arctic", "Mountains", "Ocean", "River", "Road", "Railroad",
    "Irrigation", "Mine", "Pollution", "Oasis", "Coal", "Wheat", "Game",
    "Horses", "Fish", "Whales", "Oil", "Gold", "Gems", "Furs", "Seals", "Silk",
    "Spice")]
DEFENDERS = {"Militia", "Phalanx", "Musketeers", "Riflemen", "Mech. Inf."}
ATTACKERS = {"Legion", "Chariot", "Knights", "Catapult", "Cannon", "Cavalry",
             "Armor", "Artillery"}
SENTRY = {"Trireme", "Sail", "Frigate", "Ironclad", "Cruiser", "Transport",
          "Battleship", "Carrier", "Submarine", "Diplomat", "Caravan",
          "Fighter", "Bomber", "Nuclear"}
GOOD_CITY_TERRAIN = {"Grassland", "Plains", "River", "Hills"}
BEST_CITY_TERRAIN = {"Plains", "River", "Hills"}
IMPROVABLE = {"Grassland", "Plains", "Desert", "River", "Hills"}

DOSBOX_EXE = r"C:\Program Files (x86)\DOSBox-0.74-3\DOSBox.exe"

user32 = ctypes.windll.user32
VK_F12 = 0x7B


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


# --- perception -------------------------------------------------------------

class Frame:
    def __init__(self, img):
        self.img = img
        self.px = img.load()

    def is_map_view(self):
        px = self.px
        panel = sum(px[x, y] in PANEL_GREYS for x in range(4, 76, 4)
                    for y in range(150, 196, 4))
        # The panel's right border is a solid dark column next to the map.
        # The lower panel can be filled with stacked-unit icons. Confirm the
        # unit text when that leaves fewer exposed grey background pixels.
        panel_present = panel > 150 or (panel > 80 and UnitInfo(self.panel_lines()).valid)
        return panel_present and px[0, 4] == BLACK

    def has_popup(self):
        """Require a closed dialog frame; ocean bands are not popups."""
        return (worker_notice.signature(self) is not None or menus.city_name_dialog(self) is not None or menus.unknown_city_dialog(self) is not None or
                menus.map_dialog_bounds(self) is not None or self.is_technology_notice())

    def is_technology_notice(self):
        """Small 'Zulus take / Pottery.' notifications are under 100px wide."""
        bounds = menus.dialog_bounds(self, 90, 85)
        if bounds is None:
            return False
        x0, y0, x1, y1 = bounds
        rows = menus.rows(self, x0=x0, x1=x1, y0=y0, y1=y1,
                          ink=(235, 235, 235))
        for (y, _, title), (next_y, _, advance) in zip(rows, rows[1:]):
            if (next_y == y + 8 and title.strip(' ?').endswith(' take') and
                    ''.join(advance.strip(' ?.').split()).casefold() in
                    {''.join(t.split()).casefold() for t in menus.TECHS}):
                return True
        return False

    def is_dimmed_map(self):
        """Map layout during a palette fade, including no active unit."""
        px = self.px
        dark = sum(r == g and 0 <= b - r <= 5 and 40 <= r <= 130
                   for x in range(4, 76, 4) for y in range(150, 196, 4)
                   for r, g, b in [px[x, y]])
        # The cyan panel header remains identifiable during the fade, unlike
        # unit text, which is absent between turns and after discoveries.
        header = sum(r < 30 and 60 < g < 220 and abs(g-b) < 15
                     for x in range(4, 76, 2) for r, g, b in [px[x, 62]])
        border = sum(r == g == b and 15 <= r <= 90
                     for y in range(65, 196, 8) for r, g, b in [px[79, y]])
        return dark > 80 and header >= 25 and border >= 12 and px[0, 4] == BLACK

    def continue_prompt(self):
        """Explicit informational acknowledgement, never a yes/no choice."""
        scene=scene_recognition.informational(self)
        if scene:
            return scene
        if self.is_powergraph():
            return 'civilization power graph'
        for ink in ((235, 235, 235), BLACK):
            for _, _, text in menus.rows(self, x0=80, y0=110, ink=ink):
                normalized = ' '.join(text.lower().split())
                if 'press any key to continue' in normalized:
                    return 'press any key to continue'
        # The answered quiz leaves its options visible while reporting success
        # in blue. Recognise the positive result, not merely the quiz title.
        blue = ' '.join(text for _, _, text in menus.rows(
            self, x0=40, y0=15, y1=50, ink=(121, 142, 255)))
        if 'Congratulations, you have proven your' in blue and 'worthiness.' in blue:
            return 'quiz success acknowledgement'
        failure = ' '.join(text for _, _, text in menus.rows(
            self, x0=40, y0=20, y1=50, ink=(247, 85, 85)))
        if ('Word of your lack of knowledge spreads' in failure and
                'realm soldiers return to their homes.' in failure):
            return 'quiz failure acknowledgement'
        # The world-ranking report has no written continue prompt. Require
        # its title, civilization entry, and the distinctive teal background.
        ranking = ' '.join(text for _, _, text in menus.rows(
            self, y0=8, y1=185, ink=(235, 235, 235)))
        if ("Civilizations in the World'" in ranking and
                'Civilization of the ' in ranking and
                sum(self.px[x, y] == (0, 170, 170)
                    for x in range(0, 320, 8) for y in range(100, 200, 8)) > 450):
            return 'world ranking acknowledgement'
        if self.is_newspaper():
            return 'newspaper acknowledgement'
        # A rival launching a ship is informational, not outcome evidence.
        # Require the exact announcement suffix and an otherwise black page.
        if sum(self.px[x, y] == BLACK for x in range(0, 320, 4)
               for y in range(0, 200, 4)) >= 3900:
            lines = menus.rows(self, y0=88, y1=112, ink=(235, 235, 235))
            if len(lines) == 1 and re.fullmatch(
                    r'[A-Za-z?]+ build space ship\.', lines[0][2].strip()):
                return 'rival spaceship announcement'
        return None

    def is_powergraph(self):
        """Fixed report title plus gray plot and six mostly intact vertical rails."""
        px = self.px
        if sum(px[x, y] == (77, 77, 77)
               for x in range(8, 312, 4) for y in range(12, 192, 4)) < 2800:
            return False
        if any(sum(px[x, y] == BLACK for y in range(10, 192)) < 160
               for x in (54, 104, 154, 204, 254, 304)):
            return False
        title = ocr.read_line(px, 0, 320, 2, ink=(235, 235, 235), learn=False)
        return re.fullmatch(r'CIVILI[Z?]ATION POWERGraph', title.strip()) is not None

    def is_newspaper(self):
        """Fixed wing masthead artwork, enclosing rules, and painted story text.

        Discovery and cabinet newspapers share this artwork. A blank partial
        page lacks it; no general fullscreen key fallback is implied.
        """
        px = self.px
        if sum(px[x, 1] == BLACK for x in range(320)) < 310 or \
                sum(px[x, 35] == BLACK for x in range(320)) < 310:
            return False
        # Only the wing artwork is invariant: FLASH/EXTRA and the headline
        # above it vary between editions. Exclude that variable top strip.
        signature = hashlib.sha256(bytes(px[x, y] == BLACK
                    for y in range(12, 27) for x in range(3, 58))).hexdigest()
        return (signature == '9568622067512dfbf05c8229672ebd3f0155d8635e06ef03f730edaf36755f26'
                and sum(px[x, y] == BLACK for y in range(40, 94)
                        for x in range(4, 316)) >= 100)

    def panel_lines(self):
        lines = []
        for i in range(8):
            chars = ocr.read_chars(self.px, PANEL_X0, PANEL_X1, UNIT_LINE_Y + 8 * i)
            text = "".join(c for c, _ in chars)
            if "?" in text:
                # Teach the OCR new letters from words we can pin down.
                vocab = UNIT_NAMES if i == 1 else TERRAIN_WORDS if i >= 3 else ()
                hit = ocr.resolve(text, vocab) if vocab else None
                if hit and hit[1] == 0:
                    ocr.learn_from(chars, hit[0])
                    text = hit[0]
            lines.append(text.strip())
        return lines

    def is_diplomacy(self):
        return diplomacy.is_scene(self)

    def is_bordered_page(self):
        """Civilopedia-style pages (new advance, wonders, encyclopedia):
        a two-colour Greek-key frame down both side edges (red or grey)."""
        px = self.px
        pts = [(x, y) for x in list(range(0, 8)) + list(range(312, 320))
               for y in range(20, 180, 4)]
        counts = Counter(px[p] for p in pts)
        common = counts.most_common(2)
        top_two = sum(n for _, n in common)
        return (len(common) == 2 and common[1][1] > .05 * len(pts)
                and top_two > 0.7 * len(pts) and BLACK not in dict(common))

    def in_game(self):
        return (self.is_map_view() or self.is_diplomacy() or
                self.is_city_screen() or self.is_bordered_page())

    def is_city_screen(self):
        px = self.px
        red = sum(px[x, y] == (247, 85, 85) for x in range(286, 316, 2)
                  for y in range(191, 198))
        return red > 40

    def end_of_turn(self):
        text = " ".join(ocr.read_line(self.px, PANEL_X0, PANEL_X1, y, learn=False)
                        for y in range(118, 150))
        return "End of Turn" in text or "Press Enter" in text

    def city_roster_title(self):
        if not self.is_city_screen():return None
        px=self.px
        # The city display uses a five-pixel title and a blue Info-tab font,
        # not the eight-pixel black menu font. Verify its selected-tab artwork.
        signature=hashlib.sha256(bytes(px[x,y]==(48,77,178)
            for y in range(106,115) for x in range(96,128))).hexdigest()
        if signature!='6ac32b4d57cf250fad599473457ca66dc61ab866b626bd5c3acd65c367038d85':return None
        if sum(px[x,y]==(235,235,235) for y in range(106,115) for x in range(96,128))<150:return None
        return ocr.read_line(px,0,210,2,h=5,ink=production.TITLE_INK,font='small',learn=False)

    def emissary_prompt(self):
        """Identify the actual question and highlighted Yes, independent of map pixels."""
        header = menus.find_text(self, 'An emissary from the', ink=(235,235,235))
        question = menus.find_text(self, 'Will you receive him?', ink=(235,235,235))
        yes = menus.find_text(self, 'Yes.', ink=BLACK)
        if not header or not question or not yes:
            return None
        y, x = yes
        if (question[0]-header[0] != 24 or y-question[0] != 8 or
                abs(header[1]-question[1]) > 2 or abs(x-question[1]) > 12):
            return None
        cyan = sum(r < 120 and g > 200 and b > 200
                   for xx in range(max(0,x-6), min(320,x+70))
                   for yy in range(y,y+8) for r,g,b in [self.px[xx,yy]])
        return yes if cyan >= 100 else None

    def is_city_tile(self, c, r):
        px = self.px
        x0, y0 = MAP_X + TILE * c, MAP_Y + TILE * r
        cnt = Counter(px[x, y] for x in range(x0 + 1, x0 + 15)
                      for y in range(y0 + 1, y0 + 15))
        grey = cnt.pop(WALL_GREY, 0)
        cnt.pop(BLACK, 0)
        if not cnt:
            return False
        (fill, n), = cnt.most_common(1)
        others = sum(cnt.values()) - n
        return n >= 60 and grey >= 30 and others <= 15

    def terrain_grid(self):
        """What each visible map square is: 'L' land, 'W' water, '.' unexplored.

        Unexplored squares are solid black; ocean squares are clearly blue
        on average; everything else (grass, hills, cities, units) is land.
        """
        if getattr(self, "_grid", None) is None:
            a = np.asarray(self.img, dtype=np.int16)
            grid = []
            for r in range(ROWS):
                row = []
                for c in range(COLS):
                    t = a[MAP_Y + TILE * r:MAP_Y + TILE * (r + 1),
                          MAP_X + TILE * c:MAP_X + TILE * (c + 1)].reshape(-1, 3)
                    if (t.sum(axis=1) == 0).mean() > 0.6:
                        row.append(".")
                    else:
                        m = t.mean(axis=0)
                        blue = m[2] > m[0] + 40 and m[2] > m[1] + 20
                        row.append("W" if blue else "L")
                grid.append(row)
            self._grid = grid
        return self._grid

    def tile_black_fraction(self, c, r):
        px = self.px
        x0, y0 = MAP_X + TILE * c, MAP_Y + TILE * r
        pts = [(x, y) for x in range(x0, x0 + 16, 3) for y in range(y0, y0 + 16, 3)]
        return sum(px[p] == BLACK for p in pts) / len(pts)


SETTLER_KEYS = {"b", "r", "i", "m"}   # only Settlers may get these


class UnitInfo:
    def __init__(self, lines):
        # Veteran units insert a status row before Moves/home/terrain.
        lines = list(lines)
        if len(lines) > 3 and lines[2] == "Veteran":
            lines.pop(2)
        self.lines = lines
        self.civ = lines[0]
        raw = lines[1]
        if raw in UNIT_NAMES:
            self.type = raw
        else:
            match = difflib.get_close_matches(raw, UNIT_NAMES, n=1, cutoff=0.6)
            self.type = match[0] if match else None
        self.raw_type = raw
        m = re.search(r"Moves:\s*(\S+)", lines[2] or "")
        self.moves = m.group(1) if m else None
        self.terrain = set()
        for ln in lines[3:]:
            m = re.fullmatch(r"\((.*)\)", ln)
            if m:
                self.terrain.add(m.group(1))

    @property
    def valid(self):
        return self.moves is not None and bool(self.raw_type)

    def key(self):
        return tuple(self.lines)

    def __repr__(self):
        return f"{self.type or '?' + self.raw_type} moves={self.moves} {sorted(self.terrain)}"


# --- the bot ----------------------------------------------------------------

class GameTurnChanged(Exception):
    """Discard the remaining inputs of a plan from the previous game turn."""


class BotStop(KeyboardInterrupt):
    """A control failure, kept distinct from the user's stop request."""

    def __init__(self, reason):
        self.reason = reason
        super().__init__(reason)


class Bot(city_security.DefenseMixin,exploration_director.ExplorationMixin):
    DIRECTION_KEYS=DIRS
    def __init__(self, hwnd, max_turns=None, verbose=False, recorder=None):
        self.hwnd = hwnd
        self.recorder = recorder
        self.unit_readiness_enabled=True
        self.brain_scope = "all"
        self.max_turns = max_turns
        self.verbose = verbose
        self.game_clock = turn_accounting.Clock()
        self.turns_seen = self.game_clock  # legacy len() callers now use elapsed native turns
        self.stuck = 0
        self.last_year = None
        self.idle_sig, self.idle_since = None, time.time()
        self.idle_warned = False
        self.planner = production.Planner()
        self.managed = {}       # city name -> turn its production was set
        self.want_change = False
        self.researching = None
        self.monarchy_known = False
        self.revolution_done = False
        self.want_revolution = False
        self.revolution_turn = -99
        self.lux = 0            # current luxury rate (%), as far as we know
        self.lux_pending = None
        self.last_disorder_turn = 0   # quiet spell counts from when we start
        self.disorder_seen = False
        self.tax = None
        self.tax_pending = None
        self.tax_initialised = 0    # attempts at setting the starting tax
        self.funds_low = False
        self.garrison = {}      # city name -> defenders fortified there
        self.heading = None     # explorer's last direction
        self.treaty_block = False
        self.last_sig, self.repeat = None, 0
        try:
            self.state = gamestate.GameState(hwnd)
        except OSError:
            self.state = None          # can't read memory: screen-only mode
        self.last_snap, self.snap_time, self.me = None, 0, None
        self.state_checked_turn = -1
        self.defended_turn = {}        # city -> turn we last reacted to a threat
        self.defense_due = False
        self.diplo_before, self.diplo_answers, self.diplo_shots = None, [], []
        self.diplomacy_guard = diplomacy.ProgressGuard()
        self.production_guard = diplomacy.ProgressGuard()
        self.government_guard = diplomacy.ProgressGuard()
        self.worker_ids = set()       # memory ids of Settlers assigned to work land
        self.worker_jobs = {}         # id -> ((x, y), job)
        self.bad_jobs = set()         # ((x, y), job) the game refused
        self.pending_job = None
        self.site_targets = {}        # Settlers id -> (x, y) city site
        self.bad_sites = set()        # sites we couldn't reach (treaties)
        self.settler_blocks = {}      # Settlers id -> times blocked
        self.reinforce = {}           # unit id -> city it is marching to
        self.chronicle = chronicle.Chronicle(LOG_DIR, log)
        self.templed_turn = {}         # city -> turn we last forced a Temple
        self.force_temple = set()
        self.last_shields = {}         # city -> shields in the box last turn
        self.last_production = {}
        self.production_switches = {}
        self.reviewed_turn = {}        # city -> turn production was last re-chosen
        self.prev_units = None         # our units last turn (id -> unit)
        self.support_cap = {}          # city id -> (units it can pay for, at size)
        self.brain = None              # brain.Brain when --brain is given
        self.strategist = strategist.Strategist(None, log)
        self.free_sites = 3            # legal city sites near our cities
        self.cities_checked = False    # each city opened once to read its units
        self.force_defender = set()    # cities whose next build must be a defender
        self.options_done = False
        self.quiz_pending = None
        self.last_key, self.last_pos = None, None
        self.last_map_pos = None
        self.blocked = {}        # world square -> turn a treaty prompt stopped us there
        self.rejected_moves = movement.RejectedMoves()
        self.moving_unit_id = None
        self.city_assault=None
        self.scout_turn = -99    # last turn we saw/assigned a scout
        self.scout_ids = set()   # memory ids of units exploring the world
        self.last_full_snap = 0
        os.makedirs(LOG_DIR, exist_ok=True)

    # -- io helpers
    def grab(self):
        frame = Frame(winio.capture(self.hwnd))
        if not hasattr(self, 'recent_frames'):
            self.recent_frames = deque(maxlen=20)
        now = time.monotonic()
        frame.captured_at=now
        if not self.recent_frames or now - self.recent_frames[-1][0] >= .5:
            self.recent_frames.append((now, frame.img.copy()))
        return frame

    def save_recent_frames(self, tag):
        """Preserve pre-exit evidence, not just the final empty DOS prompt."""
        paths = []
        for index, (_, image) in enumerate(getattr(self, 'recent_frames', ())):
            path = os.path.join(LOG_DIR, f'{tag}_recent_{index:02d}.png')
            image.save(path)
            paths.append(path)
        if getattr(self,'recorder',None) and paths:
            self.recorder.event('diagnostic_frames', reason=tag, paths=paths,
                                turn=len(self.turns_seen))

    def press(self, k, **kw):
        # winio.key always checks immediately before sending. Enter also needs
        # the early check before calculating its semantic confirmation context.
        if winio.INPUT_GUARD is not None and (not getattr(self,'fast_controller',False) or k.lower()=='enter'):
            winio.INPUT_GUARD(self.hwnd)
        caller=inspect.currentframe().f_back
        purpose=caller.f_code.co_name
        source_line=caller.f_lineno
        del caller
        if k.lower()=='enter':
            if not winio.ready(self.hwnd):raise winio.NotFocused('Enter target is not ready')
            frame=self.grab()
            try:context=confirmation_guard.context(frame)
            except (OSError,ValueError,TypeError,AttributeError):context=['unclassified']
            try:
                state=self.snap(max_age=0)
                me=self.my_civ(state) if state is not None else None
                progress=confirmation_guard.memory_progress(state,me)
            except (OSError,ValueError,TypeError,AttributeError):progress=None
            guard=getattr(self,'enter_guard',None)
            if guard is None:self.enter_guard=guard=confirmation_guard.Guard()
            if not guard.allow(context,progress):
                evidence=dict(policy=confirmation_guard.VERSION,key=k,purpose=purpose,source_line=source_line,
                              context=context,memory_progress=progress,allowed_attempts=guard.limit,
                              turn=len(self.turns_seen))
                path=None
                try:
                    path=self.snapshot('enter_stalled',frame=frame)
                    self.save_recent_frames('enter_stalled')
                    experiments.write_json(Path(path).with_suffix('.json'),evidence)
                except (OSError,ValueError) as exc:
                    evidence['capture_error']=repr(exc)
                if getattr(self,'recorder',None):
                    try:self.recorder.event('input_retry_stalled',**evidence,screenshot=path)
                    except OSError:log('Enter guard stopped input; event storage unavailable.')
                log(f'Enter did not advance {context[0]} after two attempts ({purpose}:{source_line}); stopping. Saved {path}')
                raise BotStop('enter_stalled')
        import campaign_trace
        trace_input=(campaign_trace.enabled() and purpose=='act'
                     and getattr(self,'moving_unit_id',None) in
                     (getattr(self,'campaign_trace_ids',set())|set(getattr(getattr(self,'campaign',None),'members',{}))))
        if trace_input:
            campaign_trace.record(self,'before_input',unit_id=self.moving_unit_id,key=k)
        if getattr(self, "recorder", None):
            self.recorder.event("input_intent", key=k, modifiers=kw.get("mods", []),
                                turn=len(self.turns_seen), purpose=purpose, source_line=source_line)
        try:
            winio.key(k, **kw)
        except (winio.NotFocused,GameTurnChanged):
            if k.lower()=='enter':guard.unsent(context)
            raise
        if getattr(self, "recorder", None):
            self.recorder.event("input_sent", key=k, modifiers=kw.get("mods", []),
                                turn=len(self.turns_seen),purpose=purpose,source_line=source_line)
        if trace_input:
            campaign_trace.record(self,'after_input',unit_id=self.moving_unit_id,key=k)

    def save_stop_evidence(self):
        """Keep the stuck screen even when the external watchdog requests stop."""
        try:
            if not winio.ready(self.hwnd):
                self.save_recent_frames('stop_requested')
                return
            self.snapshot('stop_requested')
            self.save_recent_frames('stop_requested')
        except (OSError,ValueError,winio.NotFocused):
            log('Stop requested; current game capture unavailable.')

    def record_observation(self, snapshot=None, periodic=True, emit=True):
        if not getattr(self, "recorder", None):
            return None
        try:
            s = snapshot if snapshot is not None else self.snap(max_age=0)
            clock=getattr(self,'game_clock',None)
            if s is not None and clock is not None and (getattr(s,'native_turn',None) is None or s.native_turn!=clock.current):
                s=self.sync_game_clock(snapshot=s,stop_at_limit=True)
            me=self.my_civ(s) if s else None
            observation = experiments.observe_empire(s, me)
            if observation is not None and hasattr(self,'village_tracker'):
                self.observe_tribal_villages(snapshot=s,me=me,settled=False)
            if observation is not None and getattr(self,'state',None) is not None:
                try:
                    world=terrain.read_map(self.state)
                    if world is not None:
                        observation['city_roads']=dict(policy=getattr(self,'city_roads_policy','early'),
                            **city_roads.connected_pairs(world,s.cities(me)))
                except (OSError,AttributeError,TypeError,ValueError,KeyError):
                    observation['city_roads']={'available':False}
        except Exception as exc:
            self.recorder.event("state_decode_error", error=repr(exc))
            observation = None
        clock=getattr(self,'game_clock',None)
        if observation is not None and clock is not None and clock.current is not None:
            observation['clock']=clock.evidence()
        if emit:
            if observation is not None and clock is not None and clock.current is not None:
                if periodic and getattr(self,'clock_recorded_native',None)==clock.current:
                    return observation
                if periodic:self.clock_recorded_native=clock.current
            self.recorder.observe(observation, len(self.turns_seen), periodic=periodic)
            advisor=self.__dict__.get('defense_advisor')
            if advisor is not None and periodic and observation is not None:
                try:
                    prediction=advisor.observe(observation)
                    if prediction is not None:self.recorder.event('learned_defense_shadow',turn=len(self.turns_seen),**prediction)
                except (ValueError,TypeError,KeyError,OverflowError) as exc:
                    self.recorder.event('learned_defense_unavailable',turn=len(self.turns_seen),error=type(exc).__name__,changes_game_actions=False)
        return observation

    def sync_game_clock(self, snapshot=None, stop_at_limit=False):
        """Read only native state; refuse inputs on an untrusted/reset clock."""
        clock=self.game_clock
        s=snapshot
        for attempt in range(5):
            if s is None:s=self.snap(max_age=0)
            native=getattr(s,'native_turn',None) if s is not None else None
            if type(native) is int:break
            s=None
            if attempt<4:time.sleep(.1)
        else:
            raise BotStop('game_clock_unavailable')
        try:change=clock.observe(native,s.year)
        except ValueError as exc:raise BotStop(str(exc)) from exc
        if change['initial'] or change['advanced']:
            self.last_year=turn_accounting.label(s.year)
            self.idle_sig=None;self.idle_warned=False
            log(f"--- {self.last_year} (native {native}, elapsed {clock.elapsed}) ---")
            if getattr(self,'recorder',None):self.recorder.event('game_clock',turn=len(clock),**change)
            self.record_observation(s)
        if stop_at_limit and self.max_turns and clock.elapsed>=self.max_turns:
            self.record_observation(s)
            raise BotStop('turn_limit' if clock.elapsed==self.max_turns else 'turn_horizon_overshot')
        return s

    def guard_game_input(self,hwnd):
        if hwnd!=self.hwnd:return
        if self.should_stop():
            raise BotStop('user_stop')
        before=self.game_clock.current
        current=self.sync_game_clock(stop_at_limit=True)
        # A memory read may block; cancellation can arrive during that read.
        if self.should_stop():
            raise BotStop('user_stop')
        if before is not None and self.game_clock.current!=before:
            if getattr(self,'recorder',None):
                self.recorder.event('game_turn_changed_before_input',turn=len(self.game_clock),
                    previous_native_turn=before,native_turn=self.game_clock.current)
            raise GameTurnChanged()
        pending=getattr(self,'quick_input_unit',None)
        if pending is not None:
            me,uid,identity=pending
            if (current is None or current.selected_unit_id(me)!=uid
                    or quick_selection.identity_state(current,me)!=identity):
                self.selection_lease=None
                if getattr(self,'recorder',None):self.recorder.event('selection_quick_input_rejected',
                    turn=len(self.game_clock),civ=me,unit_id=uid)
                raise GameTurnChanged()  # reacquire; no key was sent

    def frames(self, n=5, gap=0.07):
        out = []
        for _ in range(n):
            out.append(self.grab())
            time.sleep(gap)
        return out

    def wait_change(self, before, timeout=2.0, menu_reader=None, stable_samples=1):
        changed = self._wait_change(before, timeout, menu_reader, stable_samples)
        if getattr(self, "recorder", None):
            caller = inspect.currentframe().f_back
            self.recorder.event("ui_wait_result", changed=changed, timeout_seconds=timeout,
                                purpose=caller.f_code.co_name, source_line=caller.f_lineno,
                                verification="ui_change_only_not_action_success",
                                turn=len(self.turns_seen))
            del caller
        return changed

    def _wait_change(self, before, timeout=2.0, menu_reader=None, stable_samples=1):
        """Wait until the panel/unit state differs from `before`."""
        end = time.time() + timeout
        before_menu = menu_reader(before) if menu_reader else None
        changed_samples=0
        while time.time() < end:
            time.sleep(.05 if getattr(self,'fast_controller',False) and stable_samples==1 else .15)
            f = self.grab()
            if menu_reader:
                after_menu = menu_reader(f)
                if after_menu is None or after_menu != before_menu:
                    changed_samples+=1
                    if changed_samples>=stable_samples:return True
                else:changed_samples=0
                continue  # cursor/map blinking is not menu acceptance
            if before.is_diplomacy():
                if not f.is_diplomacy() or diplomacy.signature(f) != diplomacy.signature(before):
                    return True
                continue  # portrait animation is not dialog progress
            if f.img.tobytes() != before.img.tobytes():
                # Ignore pure blink changes: compare panel + unit position.
                if not f.is_map_view() or f.has_popup():
                    return True
                if f.panel_lines() != before.panel_lines():
                    return True
        return False

    def snapshot(self, tag, frame=None):
        path = os.path.join(LOG_DIR, f"{time.strftime('%H%M%S')}_{tag}.png")
        (frame if frame is not None else self.grab()).img.resize((640, 400), 0).save(path)
        return path

    # -- control flow
    def should_stop(self):
        return (bool(user32.GetAsyncKeyState(VK_F12) & 0x8000) or
                bool(getattr(self, "stop_file", None) and Path(self.stop_file).exists()))

    def heartbeat(self, phase="playing"):
        path = getattr(self, "status_file", None)
        if path:
            try:
                experiments.write_json(Path(path), {
                    "phase": phase, "time": time.time(), "turns": max(0,len(self.turns_seen)-1),
                    "turn_number":len(self.turns_seen),
                    "game_clock":self.game_clock.evidence() if hasattr(self,'game_clock') else None,
                    "year": self.last_year})
            except OSError:
                pass  # transient reader/file sharing must not stop gameplay

    def wait_for_focus(self):
        paused = False
        while not winio.ready(self.hwnd):
            self.heartbeat("paused")
            if not paused:
                log("Paused (DOSBox is not the active window). Click DOSBox to resume.")
                paused = True
            time.sleep(0.5)
            if self.should_stop() or not user32.IsWindow(self.hwnd):
                return
        if paused:
            log("Resumed.")
            time.sleep(0.5)

    def run(self):
        self.sync_game_clock()
        with winio.guard_inputs(self.guard_game_input):
            return self._run()

    def _run(self):
        log("Civ auto-player running. " + ("Experimental background control; F12 to stop." if winio.BACKGROUND else "Click away from DOSBox to pause, F12 to stop."))
        winio.focus(self.hwnd)
        while True:
            self.heartbeat()
            if not user32.IsWindow(self.hwnd):
                log("DOSBox was closed - stopping.")
                return "window_closed"
            if self.recorder and getattr(self.recorder, 'confirmed_defeat', False):
                return "defeat"
            if not winio.game_running(self.hwnd):
                # DOSBox can briefly change its title while switching programs.
                time.sleep(.5)
                if winio.game_running(self.hwnd):
                    continue
                log(f"Game exit screen saved: {self.snapshot('game_exited')}")
                self.save_recent_frames('game_exited')
                log("Civilization is no longer running (DOS prompt) - stopping.")
                if not self.chronicle.reported:
                    self.chronicle.write_report()
                return "game_exited"
            if self.should_stop():
                self.save_stop_evidence()
                log("Stop requested - stopping.")
                return "user_stop"
            self.wait_for_focus()
            if self.should_stop() or not user32.IsWindow(self.hwnd):
                if user32.IsWindow(self.hwnd):self.save_stop_evidence()
                return "user_stop"
            if self.max_turns and len(self.turns_seen) > self.max_turns:
                log(f"Played {self.max_turns} turns - stopping.")
                return "turn_limit"
            try:
                self.step()
            except GameTurnChanged:
                self.repeat=0;self.last_sig=None
                continue  # inspect the fresh turn before sending another action
            except winio.NotFocused:
                # A user switching windows is a normal pause, not a corrupt
                # game/control failure that should invalidate an experiment.
                log("Input paused because DOSBox lost focus.")
                if self.recorder:
                    self.recorder.event("focus_pause", turn=len(self.turns_seen))
            except Exception as e:  # keep playing through odd screens
                log(f"error: {e!r}")
                if self.recorder:
                    self.recorder.event("control_error", error=repr(e), turn=len(self.turns_seen))
                time.sleep(1)

    def finish_diplomacy(self):
        """Back on the map after a meeting: log what it changed."""
        before, self.diplo_before = self.diplo_before, None
        self.diplomacy_guard = diplomacy.ProgressGuard()
        after = self.snap(max_age=0)
        me = self.my_civ(after) if after else None
        if after is None or me is None:
            return
        try:
            event = diplolog.summarize(before, after, me, self.diplo_answers)
            event["screenshots"] = self.diplo_shots
            diplolog.write(event, LOG_DIR)
            log(f"  DIPLOMACY RESULT: {diplolog.describe(event)}")
        except Exception as e:          # logging must never stop the game
            log(f"  (couldn't log diplomacy: {e!r})")

    def step(self):
        f = self.grab()
        if self.handle_unknown_city(f):return
        if self.handle_worker_notice(f):return
        if hasattr(self,'village_tracker'):self.observe_tribal_villages(frame=f)
        if not f.is_map_view() or f.has_popup():
            self.selection_lease=None
            self.selection_acquired(resolved=False)
        if self.handle_city_name(f):return
        if getattr(self, 'capital_build_pending', None) is not None and f.is_map_view() and not f.has_popup():
            self.check_capital_build(f)
        if getattr(self,'founding_since',None) is not None and f.is_map_view():
            self.founding_since=None
        if hasattr(self,'technology_notice_guard') and f.is_map_view() and not f.has_popup():
            del self.technology_notice_guard
        self.reset_acknowledgement_on_map(f)
        if hasattr(self, 'emissary_guard') and not f.emissary_prompt():
            self.emissary_guard = diplomacy.ProgressGuard()
        if f.is_map_view():
            self.unknown_since = None
        if not f.is_map_view() and (f.is_dimmed_map() or f.img.getbbox() is None):
            self.unknown_since = None
            now = time.monotonic()
            since = getattr(self, 'dimmed_since', None)
            if since is None:
                self.dimmed_since = now
                log('Map palette is transitioning; waiting without sending keys.')
            elif now - since >= 5:
                self.snapshot('dimmed_map_timeout', frame=f)
                raise BotStop('dimmed_map_timeout')
            time.sleep(.2)
            return
        self.dimmed_since = None
        if self.diplo_before is not None and f.is_map_view() and not f.has_popup():
            self.finish_diplomacy()
        if not f.is_map_view():
            if hasattr(self,'identity_unstable_since'):del self.identity_unstable_since
            self.idle_sig = None
            return self.handle_fullscreen(f)
        if f.has_popup():
            if hasattr(self,'identity_unstable_since'):del self.identity_unstable_since
            self.idle_sig = None
            return self.handle_popup(f)
        self.track_year(f)
        if self.max_turns and len(self.turns_seen) > self.max_turns:
            self.record_observation()
            return  # capture the final boundary before sending any more actions
        info = UnitInfo(f.panel_lines())
        # Some government dialogs are narrower than the generic popup
        # detector. Route them before treating the map as a playable turn.
        if not info.valid and not f.end_of_turn() and self.handle_government(f):
            self.idle_sig = None
            return
        if self.empire_actions(f):
            self.idle_sig = None
            return
        # Observe campaign outcomes even at end-of-turn, when no active unit
        # would otherwise call military_plan (including after the last assault).
        if getattr(self,'campaign',None) is not None:
            state=self.snap(max_age=0)
            me=self.my_civ(state) if state else None
            if me is not None:self.refresh_campaign(state,me)
        if not info.valid:
            if f.end_of_turn():
                self.idle_sig = None
                if self.verbose:
                    log("  end of turn")
                self.press("enter")
                self.wait_change(f, 2.0)
                return
            # Blinking units/water are not progress. Give rival turns time
            # to finish, then report a bounded, diagnosable idle failure.
            sig = info.key()
            now = time.time()
            if sig != self.idle_sig:
                self.idle_sig, self.idle_since = sig, now
                self.idle_warned = False
            elif now - self.idle_since > 15:
                if self.handle_menus(f):
                    self.idle_sig = None
                    return
                if not self.idle_warned:
                    log(f"No playable turn/menu recognised; saved {self.snapshot('idle', frame=f)}")
                    self.idle_warned = True
                if now - self.idle_since > 30:
                    self.snapshot('unrecognized_idle_screen',frame=f)
                    self.save_recent_frames('unrecognized_idle_screen')
                    if self.recorder:
                        self.recorder.event("idle_stall", turn=len(self.turns_seen))
                    raise BotStop("unrecognized_idle_screen")
            time.sleep(0.3)
            return
        self.idle_sig = None
        self.handle_unit(info)

    def track_rates(self, f):
        """Panel shows rates as lux.tax.science in tens, e.g. '2.5.3'."""
        m = re.search(r"(\d)\.(\d)\.(\d)",
                      ocr.read_line(f.px, PANEL_X0, PANEL_X1, 89, learn=False))
        if m and self.lux_pending is None:
            self.lux = 10 * int(m.group(1))
        if m and self.tax_pending is None:
            self.tax = 10 * int(m.group(2))

    def track_year(self, f):
        self.track_rates(f)
        self.sync_game_clock(stop_at_limit=True)

    # -- screens
    def diplomacy_choice(self,frame,rows):
        offensive=getattr(self,'campaign',None)
        if (bot_profiles.army_profile(getattr(self,'bot_profile','standard'))
                and offensive is not None and offensive.phase in ('assembly','march')):
            return diplomacy.campaign_choice(frame,rows)
        return diplomacy.peace_choice(frame,rows)

    def handle_diplomacy(self, f):
        """A rival leader's screen (parchment box at the bottom).

        Recognise the conversation menu separately from two-answer offers.
        Choose from the observed highlight and bound retries on unchanged text.
        """
        if not f.is_diplomacy():
            return False
        # A verified leader scene ends the invitation interaction even when
        # this handler is reached without another top-level step().
        self.emissary_guard=diplomacy.ProgressGuard()
        invitation=self.__dict__.pop('emissary_context',None)
        shared=self.__dict__.get('enter_guard')
        if shared is not None and invitation is not None:shared.confirmed(invitation)
        if self.diplo_before is None:
            s = self.snap(max_age=0)
            if s is not None:
                self.diplo_before = s
                self.diplo_answers, self.diplo_shots = [], []
        rows = diplomacy.options(f)
        choice = self.diplomacy_choice(f, rows) if rows else None
        current = diplomacy.highlighted(f, rows) if rows else None
        if rows and (len(rows) == 2 or choice is None or current is None):
            # Text is painted over multiple frames. Two visible bullets may
            # be an unfinished three-choice menu, not a two-answer demand.
            previous, stable = diplomacy.signature(f), 0
            for _ in range(12):
                time.sleep(.15)
                f = self.grab()
                if not f.is_diplomacy():
                    return True
                sig = diplomacy.signature(f)
                stable = stable + 1 if sig == previous else 0
                previous = sig
                rows = diplomacy.options(f)
                choice = self.diplomacy_choice(f, rows) if rows else None
                current = diplomacy.highlighted(f, rows) if rows else None
                if stable >= 2 and (not rows or (choice is not None and current is not None)):
                    break
        if not self.diplomacy_guard.allow(diplomacy.signature(f)):
            log("  Diplomacy menu did not advance after two attempts - stopping input.")
            self.snapshot("diplomacy_stalled")
            raise BotStop("diplomacy_stalled")
        if not rows:
            self.press("space")
            self.wait_change(f, 1.5)
            return True
        if choice is None or current is None:
            log("  Unrecognised diplomacy options/highlight - stopping input for review.")
            self.snapshot("diplomacy_unknown", frame=f)
            raise BotStop("diplomacy_unknown")
        want, reason = choice
        shot = self.snapshot("diplomacy")
        if self.diplo_before is not None:
            self.diplo_shots.append(os.path.basename(shot))
            self.diplo_answers.append(reason)
        log(f"  diplomacy: choosing option {want + 1} ({reason})")
        for _ in range(abs(want - current)):
            self.press("down" if want > current else "up")
            time.sleep(0.15)
        selected = self.grab()
        for _ in range(10):
            if not selected.is_diplomacy() or diplomacy.signature(selected) != diplomacy.signature(f):
                return True  # inspect the new dialog before sending anything else
            if diplomacy.highlighted(selected, rows) == want:
                break
            time.sleep(.15)
            selected = self.grab()
        if diplomacy.highlighted(selected, rows) != want:
            log("  Diplomacy highlight did not reach our answer; not confirming it.")
            return True
        self.press("enter")
        # Portrait animation alone does not count as progress.
        old = diplomacy.signature(f)
        end = time.time() + 2.0
        while time.time() < end:
            time.sleep(0.2)
            after = self.grab()
            if not after.is_diplomacy() or diplomacy.signature(after) != old:
                break
        return True

    DANGER_WORDS = ("QUIT", "Quit", "Retire", "retire", "Save Game", "Load",
                    "drive contains", "disk", "Escape to cancel", "saved")

    def handle_danger(self, f):
        """Never quit, retire, save or load: back out of those prompts.

        Checked before anything else on every screen - a save prompt must
        never be answered with Enter (that would overwrite a saved game).
        """
        for ink in (BLACK, (235, 235, 235)):
            text = " ".join(t for _, _, t in menus.rows(f, ink=ink))
            for danger in self.DANGER_WORDS:
                if danger in text:
                    log(f"  backing out of a '{danger}' prompt")
                    self.press("esc")
                    self.wait_change(f, 1.0)
                    return True
        return False

    def handle_quiz(self, f):
        """The copy-protection quiz: 'Which civilization advances are
        required to learn the advance pictured below?'"""
        if quiz.result(f) is not None:
            return False  # result-page acknowledgement belongs to handle_continue
        if not self.screen_says(f, "pictured below"):
            return False
        options = quiz.read_options(f)
        if len(options) < 3:
            return False
        self.snapshot("quiz", frame=f)
        names = [name for name, _ in options]
        assessment = quiz.assess(f.img, names)
        pick, tech, score = (assessment['answer'], assessment['technology'], assessment['picture_score'])
        if getattr(self, 'recorder', None):
            self.recorder.event('quiz_assessment', **assessment)
        if not assessment['accepted']:
            if getattr(self,'recorder',None):
                self.recorder.event('quiz_answer_unverified',best_match=tech,score=float(score),options=names,
                                    assessment=assessment)
            raise BotStop('quiz_answer_unverified')
        signature = (tech, tuple(options))
        pending = getattr(self, 'quiz_pending', None)
        attempts = pending['attempts'] if pending and pending['signature'] == signature else 0
        if attempts >= 3:
            raise BotStop('quiz_input_unverified')
        self.quiz_pending = dict(signature=signature, attempts=attempts + 1)
        log(f"  QUIZ: {tech} (pixel similarity {score:.3f}; {assessment['reason']}) "
            f"-> '{pick}', input attempt {attempts + 1}")
        # Never exclude a correct answer because a key was attempted. The
        # native-turn guard may cancel input before it reaches the game.
        current = f
        for _ in range(24):
            rows = quiz.read_options(current)
            if rows != options or not self.screen_says(current, 'pictured below'):
                return True  # reacquire a complete, stable question
            selected = quiz.highlighted_option(current, rows)
            if selected is None:
                raise BotStop('quiz_highlight_unverified')
            name, y = rows[selected]
            if name == pick:
                self.press('enter')
                if getattr(self,'recorder',None):
                    self.recorder.event('quiz_answer_submitted',technology=tech,answer=pick,
                                        attempt=attempts+1,highlight_verified=True)
                absent = 0
                for _ in range(12):
                    time.sleep(.2)
                    after = self.grab()
                    verdict = quiz.result(after)
                    if verdict is not None:
                        if getattr(self,'recorder',None):
                            self.recorder.event('quiz_result_verified',technology=tech,answer=pick,
                                                result=verdict,evidence='explicit_game_message')
                        self.quiz_pending = None
                        if verdict == 'incorrect':raise BotStop('quiz_incorrect_answer')
                        return True
                    absent = absent + 1 if not self.screen_says(after, 'pictured below') else 0
                    if absent >= 2:
                        if getattr(self,'recorder',None):
                            self.recorder.event('quiz_screen_closed',technology=tech,answer=pick,
                                                correctness='not_inferred_from_screen_change')
                        self.quiz_pending = None
                        return True
                return True  # unchanged: bounded retry of the SAME answer
            self.press('down' if y < dict(options)[pick] else 'up')
            # Observe each move; dropped keys must never become a wrong Enter.
            for _ in range(5):
                time.sleep(.15)
                current = self.grab()
                if quiz.highlighted_option(current, options) != selected:
                    break
            else:
                return True
        raise BotStop('quiz_navigation_unverified')

    def handle_fullscreen(self, f):
        if self.handle_exploration_visit(f):return
        if self.handle_security_visit(f):return
        evidence = scene_recognition.ending(f)
        if evidence:
            # Observe the same terminal artwork more than once before ending
            # the attempt. The user confirmed this epilogue is the defeat scene.
            now = time.monotonic()
            since = getattr(self, 'ending_since', None)
            if since is None:
                self.ending_since = now
            elif now - since >= 1:
                self.snapshot('game_ending', frame=f)
                if self.recorder:
                    self.recorder.visual_defeat_evidence = {**evidence, 'observations': 2,
                        'interpretation_source': 'user_confirmed_scene_meaning'}
                    self.recorder.confirmed_defeat = True
                    self.recorder.event('visual_defeat', evidence=self.recorder.visual_defeat_evidence)
                raise BotStop('defeat')
            time.sleep(.2)
            return
        self.ending_since = None
        for handler in (self.handle_emissary, self.handle_danger, self.handle_quiz, self.handle_diplomacy,
                        self.handle_menus, self.handle_continue):
            if handler(f):
                self.unknown_since = None
                return
        if f.is_city_screen() and getattr(self,'roster_review',None):
            request=self.roster_review;self.roster_review=None
            s=self.snap(max_age=0);me=self.my_civ(s) if s else None
            city=self.match_roster_city(f.city_roster_title(),s.cities(me)) if me is not None else None
            if city is not None and (city['id'],city['x'],city['y'])==request:
                self.state.confirm_city_units(city['x'],city['y']);self.snap_time=0
                if getattr(self,'recorder',None):self.recorder.event('city_roster_refreshed',
                    city=city['name'],native_turn=s.native_turn)
                self.press('esc');return
        if f.is_city_screen() and self.wake_campaign_attacker(f):
            self.unknown_since=None
            return
        if f.is_city_screen() and self.want_change:
            self.unknown_since = None
            self.want_change = False
            winio.click(self.hwnd, *CHANGE_BUTTON)
            self.wait_change(f, 1.5)
            return
        # City screens, advisor reports, wonder/discovery pictures, etc.
        if self.verbose and time.time() - self.last_full_snap > 4:
            self.last_full_snap = time.time()
            self.snapshot("screen")
        if f.is_city_screen() or f.is_bordered_page():
            self.unknown_since = None
            # These identified pages can be dismissed; inspect the next
            # screen afresh instead of chaining confirmation keys.
            self.press('esc')
            self.wait_change(f, 1.5)
            return
        # DOS graphics are painted over several captured frames. An incomplete
        # page is not permission to press keys, nor yet a terminal failure.
        # Bound total waiting time; changing pixels must not reset this timer.
        now = time.monotonic()
        since = getattr(self, 'unknown_since', None)
        if since is None:
            self.unknown_since = now
            log('Unidentified screen; waiting briefly for rendering, without input.')
        elif now - since >= 3:
            log(f"Unknown fullscreen display; stopping input. Saved {self.snapshot('unknown_fullscreen', frame=f)}")
            self.save_recent_frames('unknown_fullscreen')
            if self.recorder:
                self.recorder.event('unknown_fullscreen', turn=len(self.turns_seen))
            raise BotStop('unknown_fullscreen')
        time.sleep(.15)

    def handle_continue(self, f):
        prompt = f.continue_prompt()
        if not prompt:
            return False
        if prompt=='rival spaceship announcement':
            signature=f.img.crop((0,88,320,112)).tobytes()
            now=time.monotonic()
            recovery=getattr(self,'spaceship_ack',None)
            if recovery is None:self.spaceship_ack=recovery=notice_recovery.Announcement(signature,now)
            action=recovery.action(signature,now)
            if action=='stop':
                self.snapshot('acknowledgement_stalled',frame=f)
                raise BotStop('acknowledgement_stalled')
            if action=='wait':time.sleep(.15)
            else:
                log(f'  informational page: {prompt} ({action})')
                self.press(action)
                self.wait_change(f,1.5)
            return True
        if prompt=='city founding animation':
            # City animations can last longer than the generic rendering
            # timeout. One skip/acknowledgement, then observe without repeats.
            now=time.monotonic()
            since=getattr(self,'founding_since',None)
            if since is None:
                self.founding_since=now
                self.press('space')
                self.wait_change(f,1.5)
            elif now-since>=20:
                self.snapshot('founding_animation_stalled',frame=f)
                raise BotStop('founding_animation_stalled')
            else:
                time.sleep(.15)
            return True
        if not hasattr(self, 'acknowledgement_guard'):
            self.acknowledgement_guard = diplomacy.ProgressGuard()
        signature = (prompt, None if prompt=='leader welcome acknowledgement'
                     else f.img.crop((0, 0, 320, 100)).tobytes())
        if not self.acknowledgement_guard.allow(signature):
            self.snapshot('acknowledgement_stalled', frame=f)
            raise BotStop('acknowledgement_stalled')
        log(f'  informational page: {prompt}')
        self.press('space')
        self.wait_change(f, 1.5)
        return True

    def reset_acknowledgement_on_map(self, f):
        # Repeated notices in later turns are new encounters. A palette fade
        # or animated pixels on the same page are not evidence of progress.
        if (hasattr(self,'acknowledgement_guard') and f.is_map_view() and
                not f.has_popup() and not f.continue_prompt()):
            del self.acknowledgement_guard
        if (hasattr(self,'spaceship_ack') and f.is_map_view() and
                not f.has_popup() and not f.continue_prompt()):
            del self.spaceship_ack

    def handle_emissary(self, f):
        signature=diplomacy.emissary_signature(f)
        if signature is None:
            return False
        if not hasattr(self, 'emissary_guard'):
            self.emissary_guard = diplomacy.ProgressGuard()
        guard=self.emissary_guard
        before=(guard.last,guard.repeats)
        clock=self.__dict__.get('game_clock')
        key=(getattr(clock,'current',None),signature)
        if not guard.allow(key):
            self.snapshot('emissary_stalled', frame=f)
            raise BotStop('emissary_stalled')
        try:self.press('enter')
        except (GameTurnChanged,winio.NotFocused):
            guard.last,guard.repeats=before
            raise
        self.emissary_context=['emissary',signature.hex()]
        advanced=self.wait_change(f,2.5,menu_reader=diplomacy.emissary_signature,stable_samples=2)
        if advanced is True:
            self.emissary_guard=diplomacy.ProgressGuard()
            shared=self.__dict__.get('enter_guard')
            if shared is not None:shared.confirmed(['emissary',signature.hex()])
            self.__dict__.pop('emissary_context',None)
        if getattr(self,'recorder',None):
            self.recorder.event('emissary_prompt_input',turn=len(self.turns_seen),signature=signature.hex(),
                native_turn=getattr(clock,'current',None),prompt_advanced=advanced is True,verification='prompt_transition_not_treaty_result')
        return True

    def choose_production(self, f):
        """If a production menu is showing, pick an item. Returns True if so."""
        menu = production.read_menu(f)
        if not menu:
            return False
        city, items = menu
        if not city:
            # Item rows are already recognised. Never send generic Enter to
            # a damaged production dialog repeatedly or silently pick defaults.
            log("  Production rows found but city title is unreadable - stopping input.")
            self.snapshot('production_title_unknown', frame=f)
            raise BotStop('production_title_unknown')
        names = [n for n, _, _ in items]
        self.production_trace = {"model_requested": False, "source": "rules",
                                 "override": None, "seconds": 0}
        forced_choice = None
        if not production.best_defender(names):
            log(f"  build menu shows no defenders - saved {self.snapshot('menu_nodef')}")
        s0 = self.snap()
        known = [c["name"] for c in (s0.cities() if s0 else [])]
        if '?' in city:
            city = production.resolve_city(city, known)
            if city is None:
                self.snapshot('production_city_ambiguous', frame=f)
                raise BotStop('production_city_ambiguous')
        if city not in known and not city.isupper():
            fits = [k for k in known if k.startswith(city) and len(k) - len(city) <= 2]
            if len(fits) == 1:
                city = fits[0]
        rec0 = next((x for x in (s0.cities() if s0 else []) if x["name"] == city or
                     x["name"].upper() == city), None)
        if rec0 is not None:
            self.confirm_production_city_units(f,rec0)
        if city.isupper():                  # small-font menu: name in capitals
            real = next((c["name"] for c in (s0.cities() if s0 else [])
                         if c["name"].upper() == city), None)
            city = real or city.title()
        me0, near0 = None, []
        if s0 is not None and rec0 is not None:
            me0 = self.my_civ(s0)
            if me0 is not None:
                near0 = next((n for cc, n, _ in self.threats(s0, me0)
                              if cc['id'] == rec0['id']), [])
                if (getattr(self,'bot_profile','standard')!=berzerker.PROFILE
                        and self.protect_project(rec0, near0, self.city_defenders(s0, me0, rec0))):
                    log(f"  {city}: preserving invested project ({rec0['shields']} shields); no survival emergency")
                    self.force_defender.discard(city)
                    self.press('esc')
                    self.wait_change(f, 1)
                    return True
        if getattr(self,'bot_profile','standard')==berzerker.PROFILE and berzerker.choose_build(names):
            pick=production.choose_by_rules(names,{'bot_profile':berzerker.PROFILE},self.production_trace)
            self.planner.chosen.setdefault(city, []).append(pick)
        elif city in self.force_temple and "Temple" in names:
            forced_choice = "temple"
            pick = "Temple"
            self.production_trace["source"] = "safety_rule"
            self.production_trace['winning_rule']='forced_riot_relief'
            log(f"  {city} is rioting: building a Temple")
            self.planner.chosen.setdefault(city, []).append(pick)
        elif city in self.force_defender and production.best_defender(names):
            forced_choice = "defender"
            pick = production.best_defender(names)
            self.production_trace["source"] = "safety_rule"
            self.production_trace['winning_rule']='forced_defense_request'
            log(f"  {city} is threatened: building {pick} first")
            self.planner.chosen.setdefault(city, []).append(pick)
        else:
            s = self.snap(max_age=0)
            me = self.my_civ(s) if s else None
            rec = None
            if s is not None and me is not None:
                rec = next((x for x in s.cities(me) if x["name"] == city), None)
            if rec is None:
                pick = self.planner.choose(city, names, len(self.planner.decisions))
                self.production_trace.update(source='fallback_planner',winning_rule='city_state_unmatched_history_plan')
            else:
                if self.planner.capital is None:
                    self.planner.capital = self.capital_name(s, me)
                near = next((n for cc, n, _ in self.threats(s, me)
                             if cc["name"] == city), [])
                garrison = self.city_defenders(s, me, rec)
                best = production.best_defender(names)
                best_def = next((s.unit_type(k)["defence"] for k in range(28)
                                 if s.unit_type(k)["name"] == best), 0)
                info = {
                    "expansion_priority_v2": getattr(self, 'expansion_priority_v2', True),
                    "founder_counting": getattr(self,'experiment_variant','control')=='actual_founders',
                    "defenders": sum(u['type'] in DEFENDERS for u in garrison),
                    # only units as good as the best we can build now count
                    "modern": sum(u['type'] in DEFENDERS and u["defence"] >= best_def for u in garrison),
                    "n_cities": len(s.cities(me)),
                    "settlers": sum(u["type"] == "Settlers" for u in s.units(me)),
                    "founders": sum(u['type'] == 'Settlers' and not u.get('sentry') and not u.get('fortified') and u['id'] not in
                        (getattr(self,'worker_ids',set()) | set(getattr(self,'road_jobs',{})))
                        for u in s.units(me)),
                    "settlers_building": sum(c['id'] != rec['id'] and 0 <= c['production'] < 28
                        and s.unit_type(c['production'])['name'] == 'Settlers' for c in s.cities(me)),
                    "size": rec["size"],
                    "stored_shields": rec.get('shields'),
                    "build_turns": getattr(items, 'turns', {}),
                    "capital": city == self.capital_name(s, me),
                    "disorder": rec["disorder"],
                    "coastal": rec.get("coastal", False),
                    "threatened": bool(near),
                    # units this city pays for (the game disbands extras)
                    "supported": sum(u["home"] == rec["id"] for u in s.units(me)),
                    "cap": self.unit_cap(rec),
                    "role": (self.strategist.plan or {}).get("roles", {}).get(city, "builder"),
                    "city_target": (self.strategist.plan or {}).get("city_target", 12),
                    "free_sites": self.free_sites,
                    "need_explorer": self.scout_shortage(s, me) > 0,
                    "garrison_target": self.city_need(s, me, rec, near),
                    "spare_military": len(garrison) > self.city_need(s, me, rec, near),
                    "dedicated_defenders": sum(u['type'] in DEFENDERS for u in garrison),
                    "counterattackers": sum(u['type'] in ATTACKERS and
                        (u.get('home') == rec['id'] or (u['x'], u['y']) == (rec['x'], rec['y']))
                        for u in s.units(me)),
                }
                productivity = self.observe_city_productivity(s, me).get(rec['id'])
                if productivity:
                    info['productivity'] = productivity
                    self.production_trace['city_productivity'] = productivity
                offensive = self.refresh_campaign(s, me)
                if offensive:
                    building = {'attacker': 0, 'escort': 0}
                    for c in s.cities(me):
                        if c['id'] == rec['id'] or terrain.dist(campaign.location(c), campaign.location(offensive.base)) > 6:
                            continue
                        code = c['production']
                        name = s.unit_type(code)['name'] if 0 <= code < 28 else ''
                        if name in ATTACKERS: building['attacker'] += 1
                        if name in DEFENDERS: building['escort'] += 1
                    info['campaign_role'] = offensive.demand(rec, building)
                    info['campaign_garrison_target']=offensive.needs.get(rec['id'],info['garrison_target'])
                info['campaign_economy_ready'] = bot_profiles.campaign_ready(s.cities(me), s.gold(me))
                info.update(self.explorer_context(s,me,rec,names))
                if info.get('first_scout_priority'):
                    info['spare_military']=info['dedicated_defenders']>info['scout_garrison_target']
                info = bot_profiles.production_context(getattr(self, 'bot_profile', 'standard'), info)
                info['reserve_capital_growth'] = self.reserve_capital_growth(s, me, rec, near, garrison)
                army_budget=None
                if (getattr(self,'experiment_variant','control')==military_production.VARIANT
                        and bot_profiles.army_profile(getattr(self,'bot_profile','standard'))):
                    cities=s.cities(me);threats=self.threats(s,me)
                    needs={c['id']:self.city_need(s,me,c,near) for c,near,_ in threats}
                    queued={c['id']:s.unit_type(c['production'])['name']
                            for c in cities if c['id']!=rec['id'] and 0<=c['production']<28}
                    army_budget=military_production.plan(cities,s.units(me),queued,needs,
                        {c['id']:self.unit_cap(c) for c in cities},
                        threatened={c['id'] for c,near,_ in threats if near},
                        excluded=getattr(self,'scout_ids',set()))
                    info['sustained_army']=True
                    info['army_production_role']=army_budget['role'] if army_budget['producer']==rec['id'] else None
                explanation={}
                pick = production.choose_by_rules(names, info, trace=explanation)
                if info['founder_counting']:
                    control_pick=production.choose_by_rules(names,{**info,'founder_counting':False})
                    explanation.update(control_pick_same_context=control_pick,
                        founder_counting_changed_pick=control_pick!=pick)
                log(f"  {city}: {info}")
                if self.brain:
                    pick = self.brain_production(s, me, city, rec, names, info, pick)
                elif os.environ.get('CIV_PRODUCTION_REFLECTION') == '1':
                    pick, reflection = production.reflect_on_build(
                        pick, info, explanation, treasury=s.gold(me))
                    self.production_trace['reflection'] = reflection
                    if pick != reflection['baseline']:
                        log(f"  {city}: production reflection selects {pick} over {reflection['baseline']}")
                self.production_trace['rules_explanation']=explanation
                if productivity:
                    self.production_trace['city_productivity'] = productivity
                if army_budget is not None:self.production_trace['army_budget']=army_budget
                self.production_trace['winning_rule']=explanation['winning_rule']
                log(f"  {city}: reason={explanation['winning_rule']}; Settler constraints={','.join(explanation['settler_constraints']) or 'none recorded'}")
                self.planner.chosen.setdefault(city, []).append(pick)
        log(f"  {city}: build {pick}   (options: {', '.join(names)})")
        if s0 is not None and rec0 is not None and 0 <= rec0['production'] < 28:
            if s0.unit_type(rec0['production'])['name'] == pick:
                log(f'  {city}: confirming existing {pick} production')
                self.production_trace['unchanged_production']=True
        if rec0 is not None and rec0.get('shields',0)>0 and rec0['production']>=28:
            defenders0=self.city_defenders(s0,me0,rec0) if me0 is not None else []
            evidence=project_safety.emergency(rec0,near0,defenders0)
            if evidence['override']:
                log(f'  PROJECT OVERRIDE: {city}: {evidence}')
                self.production_trace['project_override']=evidence
            elif getattr(self,'bot_profile','standard')==berzerker.PROFILE:
                self.production_trace['project_change']={'reason':'berzerker_attack_priority',
                    'invested_shields':rec0.get('shields',0)}
            else:
                log(f'  {city}: replacing an already-completed project')
                self.production_trace['project_change']={'reason':'already_completed',
                    'invested_shields':rec0.get('shields',0)}
        self.production_trace.setdefault("proposed_action", pick)
        self.production_trace.setdefault("rules_pick", pick)
        decision_id = None
        if getattr(self, "recorder", None):
            observation = self.record_observation(periodic=False, emit=False)
            decision_id = self.recorder.decision(
                observation=observation, turn=len(self.turns_seen), city=city,
                options=names, selected_action=pick, trace=dict(self.production_trace))
        self.managed[city] = len(self.turns_seen)
        sig = (self.last_year, city, tuple(names))
        if not self.production_guard.allow(sig):
            log("  Production menu did not accept our choice - stopping input for review.")
            self.snapshot("menu_stalled", frame=f)
            raise BotStop("production_stalled")
        if not self.select_item(f, items, pick):
            if decision_id:
                self.recorder.action_result(decision_id, "input_not_confirmed")
            return True
        time.sleep(0.4)
        after = self.grab()
        remaining=production.read_menu(after)
        if remaining is not None:
            fresh=self.snap(max_age=0)
            checked,evidence=experiments.verify_production(fresh,self.my_civ(fresh) if fresh else None,city,pick)
            # Enter can commit a build while leaving the small map overlay up.
            # Recover only after verifying the chosen project in memory and UI.
            if (checked=='verified' and remaining[0].casefold()==city.casefold()
                    and production.highlighted_item(after,remaining[1]) is not None
                    and remaining[1][production.highlighted_item(after,remaining[1])][0]==pick):
                after,remaining=self.close_committed_production(after,city,pick)
                fresh=self.snap(max_age=0)
                checked,_=experiments.verify_production(fresh,self.my_civ(fresh) if fresh else None,city,pick)
                if remaining is None and checked=='verified' and getattr(self,'recorder',None):
                    self.recorder.event('committed_production_overlay_closed',city=city,unit=pick,turn=len(self.turns_seen))
            if remaining is not None or checked!='verified':
                if decision_id:self.recorder.action_result(decision_id,'input_not_confirmed',{'menu_still_open':remaining is not None})
                return True
        guard=getattr(self,'enter_guard',None)
        if guard is not None and (after.is_city_screen() or (
                getattr(after,'is_map_view',lambda:False)() and not after.has_popup())):
            # A blank repaint or unreadable menu is not verified UI departure.
            guard.confirmed(confirmation_guard.context(f))
        confirmation_status = None
        if decision_id:
            s = self.snap(max_age=0)
            status, evidence = experiments.verify_production(s, self.my_civ(s) if s else None, city, pick)
            self.recorder.action_result(decision_id, status, evidence)
            confirmation_status = status
        # A failed arrow or an open menu must not consume the safety order.
        if confirmation_status != "mismatch":
            if forced_choice == "temple":
                self.force_temple.discard(city)
            elif forced_choice == "defender":
                self.force_defender.discard(city)
        self.production_guard = diplomacy.ProgressGuard()
        if rec0 is not None and confirmation_status != 'mismatch':
            fresh=self.snap(max_age=0)
            current=next((c for c in fresh.cities() if c['name']==city),None) if fresh else None
            if current and current['production'] != rec0['production']:
                if not hasattr(self,'production_switches'):
                    self.production_switches={}
                self.production_switches[city]={'turn':len(self.turns_seen),
                    'from':rec0['production'],'to':current['production']}
        if after.is_city_screen():
            self.press("esc")       # done here: leave the city screen
            self.wait_change(f, 1.0)
        return True

    def count_free_sites(self, s, me):
        """How many legal city sites are still reachable near our cities."""
        world = terrain.read_map(self.state)
        if world is None:
            return self.free_sites
        everyone, ours, found = s.cities(), s.cities(me), []
        for c in ours:
            for _ in range(3):
                site = sites.best_site(world, (c["x"], c["y"]), everyone, ours,
                                       found + list(self.bad_sites))
                if site is None:
                    break
                found.append(site)
        if getattr(self,'recorder',None):
            self.recorder.event('expansion_site_audit',turn=len(self.turns_seen),
                available_sites=len(found),selected_sites=found,
                rejected_site_memory=list(self.bad_sites),
                **sites.audit_nearby(world,everyone,ours))
        return len(found)

    def update_plan(self, s):
        me = self.my_civ(s) if s else None
        if s is None or me is None or not s.cities(me):
            return
        turn = len(self.turns_seen)
        if turn % 5 == 0 or self.strategist.plan is None:
            self.free_sites = self.count_free_sites(s, me)
        board = strategist.scoreboard(s, me, self.free_sites)
        names = [c["name"] for c in s.cities(me)]
        self.strategist.profile=getattr(self,'bot_profile','standard')
        self.strategist.update(turn, board, names, self.capital_name(s, me), s.techs(me))

    def brain_production(self, s, me, city, rec, names, info, rules_pick):
        """Ask the model; keep its choice unless it breaks a hard rule."""
        military = set(DEFENDERS) | set(ATTACKERS)
        extra = {"This city": f"{city}, size {info['size']}, "
                              f"{info['defenders']} defenders "
                              f"({info.get('modern', '?')} up to date), "
                              f"can pay upkeep for about {info.get('cap', '?')} units, "
                              f"currently pays for {info.get('supported', '?')}",
                 "Capital": "yes" if info["capital"] else "no",
                 "Rules engine suggests": rules_pick,
                 "Game plan": self.strategist.text()}
        state = brain.describe_empire(s, me, city, extra)
        memories = []
        memory = getattr(self, 'production_memory', None)
        if memory is not None:
            own = experiments.observe_empire(s, me)
            features = production_memory.city_features(own, city) if own else None
            if features is not None:
                memories = memory.retrieve(features, names,
                    difficulty=getattr(self, 'difficulty', 'unknown'),
                    exclude_run=getattr(getattr(self, 'recorder', None), 'run_id', None))
                context = memory.prompt(memories)
                if context:
                    state += '\n\n' + context
        pick, why, source = self.brain.ask(f"What should {city} build next?",
                                           state, names, rules_pick)
        result = self.brain.last_result or {}
        self.production_trace = {"model_requested": True, "source": source,
                                 "rules_pick": rules_pick, "proposed_action": pick,
                                 "raw_model_choice": result.get("raw_choice"),
                                 "reason": why, "seconds": result.get("seconds", 0),
                                 "prompt_state": state, "override": None}
        if memory is not None:
            self.production_trace['memory'] = {'sha256': memory.digest,
                'example_ids': [e['id'] for e in memories]}
        if info["defenders"] < 1 and pick not in DEFENDERS and production.best_defender(names):
            log(f"  brain wanted {pick} but {city} has no defender - overruled")
            self.production_trace["override"] = "empty_city_needs_defender"
            return production.best_defender(names)
        if pick == 'Settlers' and info['size'] < 2:
            safe = rules_pick if rules_pick != 'Settlers' else next(
                (name for name in names if name != 'Settlers'), None)
            if safe is not None:
                log(f"  brain wanted Settlers but {city} is size 1 - overruled")
                self.production_trace['override'] = 'size_one_settlers'
                return safe
        full = info.get("supported", 0) >= info.get("cap", 99)
        if full and pick in military | {'Settlers'} and info["defenders"] >= 1:
            log(f"  brain wanted {pick} but {city} can't pay its upkeep - overruled")
            self.production_trace["override"] = "support_limit"
            return rules_pick
        log(f"  brain ({source}): {city} -> {pick}  ({why})")
        return pick

    # -- empire-wide decisions
    # Game options switched off at the start of every game. AutoSave must go:
    # it silently overwrites save slots (CIVIL4...). The rest just remove
    # screens the bot doesn't need, and make the AI's turns instant.
    OPTIONS_OFF = ("AutoSave", "Animations", "Enemy Moves", "Civilopedia Text",
                   "Palace")

    def configure_options(self, f):
        if not self.game_menu(f, "Options"):
            return False
        for _ in range(len(self.OPTIONS_OFF) + 2):
            time.sleep(0.4)
            g = self.grab()
            a = np.asarray(g.img, dtype=np.int16)
            todo = None
            for y in range(20, 110):
                text = ocr.read_line(g.px, 34, 128, y, learn=False).lstrip("?")
                if text in self.OPTIONS_OFF:
                    checked = (a[y:y + 8, 28:35].sum(axis=2) == 0).sum() > 6
                    if checked:
                        todo = (text, y)
                        break
            if not todo:
                break
            log(f"  game option: turning off {todo[0]}")
            self.select_row(g, todo[1], 36)
        self.press("esc")
        time.sleep(0.5)
        return True

    # -- live game state from DOSBox memory
    NON_COMBAT = {"Settlers", "Diplomat", "Caravan"}

    def snap(self, max_age=1.0):
        """Fresh snapshot of the game state (None if memory isn't readable)."""
        if getattr(self,'state',None) is None:
            return None
        if time.time() - self.snap_time > max_age:
            try:
                self.last_snap = self.state.snapshot()
            except OSError:
                self.last_snap = None
            self.snap_time = time.time()
        return self.last_snap

    def my_civ(self, s):
        """Our civ number, from the side panel's unit owner (e.g. 'Roman')."""
        if self.me is None:
            info = UnitInfo(self.grab().panel_lines())
            if info.valid and info.civ:
                self.me = s.civ_id(info.civ)
        return self.me

    @staticmethod
    def map_dist(a, b):
        dx = abs(a[0] - b[0])
        dx = min(dx, 80 - dx)                   # the world wraps east-west
        return max(dx, abs(a[1] - b[1]))

    def city_defenders(self, s, me, city):
        return [u for u in s.units(me)
                if (u["x"], u["y"]) == (city["x"], city["y"])
                and u["type"] not in self.NON_COMBAT and u["defence"] > 0
                and unit_roster.usable(u)]

    def review_stale_roster(self, frame, s, me, urgent_city_ids=()):
        """Refresh uncertain city troops without changing production."""
        if getattr(self,'state',None) is None:return False
        schedule=getattr(self,'roster_refresh_schedule',None)
        if schedule is None:
            schedule=unit_roster.RefreshSchedule();self.roster_refresh_schedule=schedule
        turn=getattr(s,'native_turn',None)
        if turn is None:return False
        for city in s.cities(me):
            key=(city['id'],city['x'],city['y'])
            roster=[u for u in s.units(me) if (u['x'],u['y'])==key[1:]]
            stale=[u for u in roster if not unit_roster.usable(u)]
            if not stale or not schedule.request(city,roster,turn,city['id'] in urgent_city_ids):continue
            visit=schedule.visits[key]
            if getattr(self,'recorder',None):self.recorder.event('city_roster_refresh_requested',
                city=city['name'],native_turn=turn,unit_ids=[u['id'] for u in stale],
                policy=schedule.VERSION,unchanged_attempt=visit['attempts'],
                retry_interval=visit['interval'],urgent=visit['urgent'])
            if self.open_city(frame,city['name']):
                self.want_change=False;self.roster_review=key;return True
        return False

    def capital_name(self, s, me):
        if self.planner.capital:
            return self.planner.capital
        ours = s.cities(me)
        return min(ours, key=lambda c: c["id"])["name"] if ours else None

    def city_need(self, s, me, city, near):
        """Defenders a city should have: 2 for the capital and any city of
        size 3+, otherwise 1; plus one per nearby enemy (max 3)."""
        if getattr(self,'bot_profile','standard')==berzerker.PROFILE:return 0
        base = 2 if city["size"] >= 3 or city["name"] == self.capital_name(s, me) else 1
        if getattr(self,'city_security',None) and self.city_security.recent(city):base=max(base,2)
        return min(3, max(base, 1 + len(near)))

    def threats(self, s, me):
        """For each of our cities: enemy attackers within 3 squares and how
        many defenders it has. Enemies = barbarians, and any civ we don't
        have a peace treaty with."""
        hostile = {c for c in range(8) if c != me and
                   (c == 0 or not s.diplomacy(me, c)["peace"])}
        enemies = [u for u in s.units() if u["civ"] in hostile
                   and u["attack"] > 0 and u["type"] not in self.NON_COMBAT]
        out = []
        for city in s.cities(me):
            near = [u for u in enemies
                    if self.map_dist((u["x"], u["y"]), (city["x"], city["y"])) <= 3]
            out.append((city, near, self.city_defenders(s, me, city)))
        return out

    def observe_city_productivity(self, s, me):
        """Record economic symptoms once per native turn without changing orders."""
        if not hasattr(self, 'productivity_monitor'):
            self.productivity_monitor = city_productivity.Monitor()
        monitor = self.productivity_monitor
        turn = getattr(s, 'native_turn', None)
        if type(turn) is not int:
            return {}
        previous_turn = monitor.turn
        reports = monitor.observe(turn, s.cities(me), s.units(me), s.government(me))
        if turn != previous_turn:
            for report in reports.values():
                if getattr(self, 'recorder', None):
                    self.recorder.event('city_productivity', **report)
                if report['findings']:
                    log(f"  {report['city']}: productivity review: "
                        f"{', '.join(report['findings'])}")
        return reports

    def defend_cities(self, f):
        """Emergency: an under-defended city with enemies nearby gets its
        production switched to the best defender right away."""
        s = self.snap()
        me = self.my_civ(s) if s else None
        if s is None or me is None:
            return False
        self.observe_city_productivity(s, me)
        turn = len(self.turns_seen)
        city_threats=self.threats(s,me)
        if self.review_stale_roster(f,s,me,{c['id'] for c,near,_ in city_threats if near}):return True
        self.learn_support(s, me)
        if not self.cities_checked:
            pending = [c for c in s.cities(me) if c["name"] not in self.reviewed_turn]
            if not pending:
                self.cities_checked = True
            else:
                name = pending[0]["name"]
                self.reviewed_turn[name] = turn
                log(f"  first look inside {name} (counting its units)")
                city = pending[0]
                nearby = next((near for c, near, _ in self.threats(s, me)
                               if c['id'] == city['id']), [])
                if not self.protect_project(city, nearby, self.city_defenders(s,me,city)) and self.open_city(f, name):
                    return True
        for city in s.cities(me):
            name = city["name"]
            if city["disorder"] and turn - self.templed_turn.get(name, -99) >= 10:
                near=next((n for c,n,_ in self.threats(s,me) if c['id']==city['id']),[])
                if self.protect_project(city,near,self.city_defenders(s,me,city)):
                    continue
                self.templed_turn[name] = turn
                log(f"  {name} is rioting - switching it to a Temple")
                self.force_temple.add(name)
                if self.open_city(f, name):
                    return True
        for city in s.cities(me):
            name = city["name"]
            prod, shields = city["production"], city["shields"]
            last = self.last_shields.get(name)
            self.last_shields[name] = shields
            if not hasattr(self,'last_production'):
                self.last_production={}
            previous_code=self.last_production.get(name,prod)
            self.last_production[name]=prod
            switches=getattr(self,'production_switches',{})
            switch=switches.get(name)
            stale = prod >= 128 and city["buildings"] >> (255 - prod) & 1
            finished = project_safety.completion(shields,last,prod,previous_code,turn,switch)
            if switch and (turn-switch['turn']>2 or (last is not None and shields<last)):
                switches.pop(name,None)
            if (stale or finished) and turn - self.reviewed_turn.get(name, -99) >= 2:
                self.reviewed_turn[name] = turn
                why = "already has that building" if stale else "finished a build"
                log(f"  {name} {why} - choosing what to build next")
                if self.open_city(f, name):
                    return True
        if getattr(self,'bot_profile','standard')==berzerker.PROFILE:return False
        for city, near, defenders in self.threats(s, me):
            if self.protect_project(city, near, defenders):
                continue
            need = self.city_need(s, me, city, near)
            if not near and len(s.cities(me)) < expansion_policy.EARLY_CITIES and self.free_sites > 0:
                # A quiet early city can found its next city before adding
                # optional garrisons. Actual nearby threats keep full defense.
                need = 1
            name = city["name"]
            if len(defenders) >= need or city["disorder"]:
                continue                     # fine, or rioting (can't build anyway)
            supported = sum(u["home"] == city["id"] for u in s.units(me))
            if defenders and supported >= self.unit_cap(city):
                continue                     # can't pay for another unit
            if turn - self.defended_turn.get(name, -99) < 10:
                continue                     # already acted recently
            prod = city["production"]
            if prod < 28 and s.unit_type(prod)["name"] in DEFENDERS:
                continue                     # already building a defender
            self.defended_turn[name] = turn
            kinds = ", ".join(sorted({f"{s.civ_name(u['civ'])} {u['type']}"
                                      for u in near})) or "nobody yet"
            log(f"  THREAT: {name} has {len(defenders)} defenders (want {need}); "
                f"enemies near: {kinds} - switching it to a defender")
            self.force_defender.add(name)
            if self.open_city(f, name):
                return True
        if getattr(self, 'experiment_variant', 'control') == 'safe_second_city':
            cities = s.cities(me); units = s.units(me)
            reviews = getattr(self, 'expansion_reviewed', {})
            for city, near, defenders in self.threats(s, me):
                prod = city['production']
                production_name = s.unit_type(prod)['name'] if 0 <= prod < 28 else ''
                if expansion_trial.review_due(variant=self.experiment_variant,
                        cities=cities, units=units, city=city, nearby=near,
                        defenders=defenders, need=self.city_need(s, me, city, near),
                        cap=self.unit_cap(city), free_sites=self.free_sites,
                        production_name=production_name,
                        protected=self.protect_project(city, near, defenders),
                        turn=turn, last_review=reviews.get(city['id'], -99)):
                    reviews[city['id']] = turn; self.expansion_reviewed = reviews
                    log(f"  EXPANSION TRIAL: reviewing safe second-city production in {city['name']}")
                    if self.recorder:
                        self.recorder.event('expansion_review', turn=turn, city=city['name'],
                            variant=self.experiment_variant, previous_production=prod)
                    if self.open_city(f, city['name']):
                        return True
        else:
            cities = s.cities(me); units = s.units(me)
            reviews = getattr(self, 'expansion_reviewed', {})
            for city, near, defenders in self.threats(s, me):
                prod = city['production']
                name = s.unit_type(prod)['name'] if 0 <= prod < 28 else ''
                building = sum(c['id'] != city['id'] and 0 <= c['production'] < 28
                    and s.unit_type(c['production'])['name'] == 'Settlers' for c in cities)
                if (not self.reserve_capital_growth(s, me, city, near, defenders)
                    and expansion_policy.review_due(cities=cities, units=units, city=city,
                        nearby=near, defenders=defenders, cap=self.unit_cap(city),
                        free_sites=self.free_sites, production_name=name, settlers_building=building,
                        founders=sum(u['type']=='Settlers' and not u.get('sentry') and not u.get('fortified') and u['id'] not in
                            (getattr(self,'worker_ids',set()) | set(getattr(self,'road_jobs',{}))) for u in units),
                        protected=self.protect_project(city, near, defenders), turn=turn,
                        last_review=reviews.get(city['id'], -99))):
                    reviews[city['id']] = turn; self.expansion_reviewed = reviews
                    log(f"  EXPANSION: reviewing early founder production in {city['name']}")
                    if self.recorder:
                        self.recorder.event('expansion_review', turn=turn, city=city['name'],
                            variant='early_four_cities', previous_production=prod)
                    if self.open_city(f, city['name']):
                        return True
        return False

    def reserve_capital_growth(self, snapshot, me, city, nearby, defenders):
        if os.environ.get('CIV_CAPITAL_GROWTH') != '1':
            return False
        if (city['name'] != self.capital_name(snapshot, me) or city['size'] >= 5
                or nearby or city['disorder'] or len(defenders) < self.city_need(snapshot, me, city, nearby)
                or not 2 <= len(snapshot.cities(me)) < expansion_policy.EARLY_CITIES):
            return False
        units = snapshot.units(me)
        return any(other['id'] != city['id'] and other['size'] >= 3
                   and not near and not other['disorder']
                   and len(guard) >= self.city_need(snapshot, me, other, near)
                   and sum(u['home'] == other['id'] for u in units) < self.unit_cap(other)
                   and not self.protect_project(other, near, guard)
                   for other, near, guard in self.threats(snapshot, me))

    @staticmethod
    def protect_project(city, nearby, defenders=()):
        """Nearby units alone must not cancel an invested project."""
        if city.get('disorder') and nearby:return False
        defenders=[u for u in defenders if unit_roster.usable(u)]
        prod = city.get('production', 0)
        already_built = prod >= 128 and bool(city.get('buildings', 0) >> (255 - prod) & 1)
        return (prod >= 28 and city.get('shields', 0) > 0 and not already_built
                and not project_safety.emergency(city,nearby,defenders)['override'])

    def confirm_production_city_units(self,frame,city):
        """A production dialog alone does not expose an authoritative unit roster."""
        if (getattr(self,'state',None) is None or not frame.is_city_screen()
                or self.match_roster_city(frame.city_roster_title(),[city]) is None):return False
        self.state.confirm_city_units(city['x'],city['y'])
        self.snap_time=0
        return True

    def learn_support(self, s, me):
        """Record unexplained disappearances without inventing an upkeep limit.

        Quiz penalties and UI-hidden unit slots can mimic upkeep losses.
        Even a real disappearance does not measure sustainable city production.
        """
        units = {u["id"]: u for u in s.units(me)}
        prev, self.prev_units = self.prev_units, units
        if prev is None:
            return
        enemies = [u for u in s.units() if u["civ"] != me and u["attack"] > 0]
        for uid, u in prev.items():
            if uid in units and units[uid]["type"] == u["type"]:
                continue
            if u["type"] == "Settlers":
                continue                      # consumed founding a city
            home = next((c for c in s.cities(me) if c["id"] == u["home"]), None)
            if home is None or self.map_dist((u["x"], u["y"]), (home["x"], home["y"])) > 1:
                continue
            if any(self.map_dist((e["x"], e["y"]), (u["x"], u["y"])) <= 2 for e in enemies):
                continue                      # probably killed, not disbanded
            if getattr(self, "recorder", None):
                self.recorder.event("unit_loss_unattributed", unit_id=uid, city=home["name"],
                                    unit_type=u["type"], turn=len(self.turns_seen),
                                    confidence="cause_unverified",support_budget_changed=False)
            log(f"  {home['name']}: {u['type']} missing from decoded roster near home; "
                'cause unverified, support budget unchanged')

    def unit_cap(self, city):
        cap, size = self.support_cap.get(city["id"], (None, None))
        if cap is not None and size == city["size"]:
            return cap
        return city["size"] + 1

    def open_city(self, f, name, verify_position=False):
        """Verify Find City input and departure before clicking its centered city."""
        if not self.game_menu(f,'FindCity'):return False
        time.sleep(.3)
        winio.type_text(name,interval=.06)
        expected=' '.join(name.split()).casefold()
        found=None
        for _ in range(15):
            current=self.grab();context=confirmation_guard.context(current)
            if context[0]=='find_city' and ' '.join(context[1].split()).casefold()==expected:
                found=context;break
            time.sleep(.1)
        if found is None:
            if getattr(self,'recorder',None):self.recorder.event('find_city_input_unverified',city=name,turn=len(self.turns_seen))
            self.snapshot('find_city_input_unverified',frame=current)
            self.press('esc');return False
        self.press('enter')
        g=None
        for _ in range(18):
            time.sleep(.1);candidate=self.grab()
            if self.handle_unknown_city(candidate):return False
            if candidate.is_map_view() and not candidate.has_popup() and confirmation_guard.context(candidate)[0]!='find_city':
                g=candidate;break
        if g is None:
            self.snapshot('find_city_not_closed');self.press('esc');return False
        # A new verified visit to the same city is not a failed third retry.
        # The text box can vanish before Find City's camera has centered.
        time.sleep(.8)
        import city_viewport
        square=None
        for _ in range(12):
            g=self.grab()
            if g.is_map_view() and not g.has_popup():
                square=city_viewport.centered_label(g,name)
                if square is not None:break
                if not verify_position and g.is_city_tile(7,6):
                    square=(7,6);break
                state=self.snap(max_age=0);me=self.my_civ(state) if state else None
                target=next((c for c in state.cities(me) if c['name'].casefold()==name.casefold()),None) if me is not None else None
                if target is not None:
                    visible={(x,y) for x in range(COLS) for y in range(ROWS) if g.is_city_tile(x,y)}
                    square=city_viewport.locate(visible,state.cities(),target,COLS,ROWS)
                    if square is not None:break
            time.sleep(.1)
        else:
            self.snapshot('find_city_not_centered',frame=g);return False
        guard=getattr(self,'enter_guard',None)
        if guard is not None:guard.confirmed(found)
        self.want_change=True
        winio.click(self.hwnd,MAP_X+TILE*square[0]+8,MAP_Y+TILE*square[1]+8)
        for _ in range(15):
            time.sleep(.1);opened=self.grab()
            if opened.is_city_screen():
                state=self.snap(max_age=0);me=self.my_civ(state) if state else None
                city=self.match_roster_city(opened.city_roster_title(),state.cities(me)) if me is not None else None
                if city and city['name'].casefold()==name.casefold():return True
        self.want_change=False
        self.snapshot('find_city_visit_unverified',frame=opened)
        return False

    def disorder_from_memory(self):
        s = self.snap()
        me = self.my_civ(s) if s else None
        if s is None or me is None:
            return
        rioting = [c["name"] for c in s.cities(me) if c["disorder"]]
        if rioting:
            log(f"  civil disorder in {', '.join(rioting)} (from game memory)")
            self.disorder_seen = True

    def empire_actions(self, f):
        """Revolution and luxury-rate changes, done from the GAME menu."""
        turn = len(self.turns_seen)
        self.verify_rates_from_memory(turn)
        if turn != self.state_checked_turn:
            self.state_checked_turn = turn
            s = self.snap(max_age=0)
            if getattr(self,'monarchy_experiment',False) and s is not None:
                me=self.my_civ(s)
                if me is not None:
                    if not hasattr(self,'monarchy_economy'):self.monarchy_economy=monarchy_trial.Economy()
                    self.monarchy_economy.observe(s,me,turn)
            self.record_observation(s)
            self.chronicle.update(s, self.my_civ(s) if s else None)
            self.update_plan(s)
            self.disorder_from_memory()
            self.defense_due = True
        if not self.options_done:
            self.options_done = True
            if self.configure_options(f):
                return True
        security_snapshot=self.snap(max_age=0)
        security_me=self.my_civ(security_snapshot) if security_snapshot else None
        if (getattr(self,'bot_profile','standard')!=berzerker.PROFILE
                and security_me is not None and self.security_actions(f,security_snapshot,security_me)):return True
        s_gov = self.snap()
        me_gov = self.my_civ(s_gov) if s_gov else None
        if s_gov is not None and me_gov is not None and \
                "Monarchy" in s_gov.techs(me_gov) and \
                s_gov.government(me_gov) == "Despotism":
            # However we got Monarchy (research, a village, a trade).
            self.monarchy_known = True
            if not hasattr(self,'monarchy_available_turn'):self.monarchy_available_turn=turn
            if self.revolution_done and len(self.turns_seen) - self.revolution_turn > 12:
                self.revolution_done = False     # last attempt didn't take
        monarchy_allowed=True
        if (self.monarchy_known and not self.revolution_done and getattr(self,'monarchy_experiment',False)
                and s_gov is not None and me_gov is not None):
            if not hasattr(self,'monarchy_economy'):self.monarchy_economy=monarchy_trial.Economy()
            threatened=[c['id'] for c,near,_ in self.threats(s_gov,me_gov) if near]
            report=self.monarchy_economy.review(s_gov,me_gov,turn,threatened)
            available=getattr(self,'monarchy_available_turn',turn)
            monarchy_allowed=monarchy_trial.permits(self.experiment_variant,turn,available,report['ready'])
            if getattr(self,'monarchy_review_turn',None)!=turn:
                self.monarchy_review_turn=turn
                if getattr(self,'recorder',None):
                    self.recorder.event('monarchy_readiness',turn=turn,allowed=monarchy_allowed,
                        variant=self.experiment_variant,available_turn=available,
                        fixed_delay_until=available+monarchy_trial.DELAY_TURNS if self.experiment_variant==monarchy_trial.DELAY_VARIANT else None,
                        **report)
                if not monarchy_allowed:
                    log('  MONARCHY TRIAL: waiting for fixed 15-turn interval' if self.experiment_variant==monarchy_trial.DELAY_VARIANT
                        else '  MONARCHY TRIAL: waiting for observed food/shield margins')
        if self.monarchy_known and not self.revolution_done and monarchy_allowed:
            self.revolution_turn = len(self.turns_seen)
            self.revolution_done = True
            if self.game_menu(f, "REVOLUTION"):
                self.want_revolution = True
                return True
        if (getattr(self,'experiment_variant','control')=='research_budget_recovery'
                and self.recover_research_budget(f,s_gov,me_gov,turn)):
            return True
        tax_target = None
        if self.tax is not None and self.tax_initialised < 3:
            if self.tax > strategy.TAX_START:
                tax_target = strategy.TAX_START      # science up from the start
                self.tax_initialised += 1            # retry a few times
            else:
                self.tax_initialised = 3
        if self.funds_low:
            self.funds_low = False
            if self.tax is not None and self.tax < strategy.TAX_MAX:
                tax_target = self.tax + 10
        if tax_target is not None and tax_target != self.tax and turn>=getattr(self,'rate_retry_after',{}).get('tax',0):
            log(f"  adjusting taxes {self.tax}% -> {tax_target}%")
            if self.game_menu(f, "Tax Rate"):
                self.tax_pending = tax_target
                return True
        target = self.lux
        if turn - self.last_disorder_turn >= strategy.LUX_QUIET_TURNS and self.lux > 0:
            target = self.lux - 10
            self.last_disorder_turn = turn - strategy.LUX_QUIET_TURNS // 2
        if self.lux > strategy.LUX_MAX:
            target = strategy.LUX_MAX          # safety net: never overspend
        if self.disorder_seen:
            self.disorder_seen = False
            if turn != self.last_disorder_turn:   # at most one raise a turn
                self.last_disorder_turn = turn
                target = min(self.lux + 10, strategy.LUX_MAX)
        if target != self.lux and turn>=getattr(self,'rate_retry_after',{}).get('lux',0):
            log(f"  adjusting luxuries {self.lux}% -> {target}%")
            if self.game_menu(f, "Luxuries Rate"):
                self.lux_pending = target
                return True
        if self.defense_due:
            self.defense_due = False
            if self.defend_cities(f):
                return True
        if security_me is not None and self.exploration_actions(f,security_snapshot,security_me):return True
        if self.open_campaign_roster(f):return True
        return False

    def recover_research_budget(self,frame,snapshot,me,turn):
        """Experimental treatment only; baseline rate decisions stay intact."""
        if snapshot is None or me is None:return False
        if getattr(self,'budget_review_turn',None)==turn:return False
        self.budget_review_turn=turn
        gold=snapshot.gold(me)
        previous=getattr(self,'budget_previous_gold',gold)
        self.budget_previous_gold=gold
        tax=snapshot.tax_rate(me);science=snapshot.science_rate(me)
        cities=snapshot.cities(me)
        rioting=any(c['disorder'] for c in cities)
        if rioting:self.budget_last_riot_turn=turn
        pick=research_budget.choose(tax=tax,lux=100-tax-science,gold=gold,
            funds_low=self.funds_low,rioting=rioting,
            quiet_turns=turn-max(self.last_disorder_turn,getattr(self,'budget_last_riot_turn',self.last_disorder_turn)),
            burn=max(0,previous-gold))
        if getattr(self,'recorder',None):
            self.recorder.event('research_budget_review',turn=turn,policy=research_budget.VERSION,
                                gold=gold,tax=tax,science=science,choice=pick)
        name=pick['action']
        if name is None or turn<getattr(self,'rate_retry_after',{}).get(name,0):return False
        if self.game_menu(frame,'Tax Rate' if name=='tax' else 'Luxuries Rate'):
            setattr(self,name+'_pending',pick['target'])
            self.budget_pending_order=dict(rate=name,target=pick['target'],requested_turn=turn)
            if getattr(self,'recorder',None):
                self.recorder.event('research_budget_intervention',turn=turn,rate=name,
                    target=pick['target'],reason=pick['reason'],science_before=science,gold=gold)
            return True
        return False

    def verify_rates_from_memory(self, turn):
        """Confirm map-return results; failed changes yield to other city work."""
        snapshot=self.snap()
        me=self.my_civ(snapshot) if snapshot else None
        if snapshot is None or me is None:return
        try:
            tax=snapshot.tax_rate(me);science=snapshot.science_rate(me)
            if not all(type(value) is int and 0<=value<=100 and value%10==0 for value in (tax,science)) or tax+science>100:return
        except (AttributeError,TypeError,ValueError):return
        actual=dict(tax=tax,lux=100-tax-science)
        if not hasattr(self,'rate_retry_after'):self.rate_retry_after={}
        for name,value in actual.items():
            pending=getattr(self,name+'_pending',None)
            if pending is not None:
                verified=pending==value
                budget_order=getattr(self,'budget_pending_order',None)
                if budget_order and budget_order['rate']==name and budget_order['target']==pending:
                    if getattr(self,'recorder',None):
                        self.recorder.event('research_budget_result',turn=turn,**budget_order,
                                            verified=verified,observed=value,science_after=science)
                    self.budget_pending_order=None
                if not verified:self.rate_retry_after[name]=turn+3
                if getattr(self,'recorder',None):self.recorder.event('rate_change_result',rate=name,target=pending,observed=value,verified=verified,turn=turn)
                setattr(self,name+'_pending',None)
            setattr(self,name,value)

    def game_menu(self, f, label):
        """Open the GAME menu (Alt+G) and click the item containing `label`."""
        hit = None
        for attempt in range(3):            # Alt+G is sometimes swallowed
            self.press("g", mods=["alt"])
            for _ in range(4):              # give the menu time to draw
                time.sleep(0.4)
                g = self.grab()
                hit = menus.find_text(g, label, x0=20, x1=105, y1=100)
                if hit:
                    break
            if hit:
                break
            self.press("esc")
            time.sleep(0.4)
        if not hit:
            log(f"  couldn't find '{label}' in the GAME menu")
            self.press("esc")
            return False
        self.click_and_wait(g, hit[1], hit[0] + 3)
        return True

    def note_popup_text(self, f):
        """Look for news we react to (civil disorder) in a popup's text."""
        text = " ".join(t for _, _, t in menus.rows(f, x0=80))
        text += " " + " ".join(t for _, _, t in menus.rows(f, x0=80, ink=(235, 235, 235)))
        if "Funds" in text or "funds" in text:
            log("  funds running low - raising taxes")
            self.funds_low = True
        if "isorder" in text or "ISORDER" in text or "riot" in text.lower():
            log("  civil disorder reported - raising luxuries")
            self.disorder_seen = True

    def handle_menus(self, f):
        """Make a deliberate choice in any menu we understand."""
        if self.handle_danger(f):
            return True
        if self.choose_production(f):
            return True
        # Revolution confirmation (only when we asked for it).
        if self.want_revolution:
            hit = menus.find_text(f, "Yes, we need")
            if hit:
                log("  REVOLUTION! (switching to Monarchy)")
                self.want_revolution = False
                self.select_row(f, hit[0], hit[1])
                return True
        # Luxury-rate dialog (only when we opened it).
        if self.lux_pending is not None and menus.find_text(f, "Luxuries,"):
            hit = menus.find_text(f, f"{self.lux_pending}% Luxuries")
            if hit:
                log(f"  luxury rate -> {self.lux_pending}%")
                self.select_row(f, hit[0], hit[1])
                return True
        if self.tax_pending is not None and menus.find_text(f, "Tax,"):
            hit = menus.find_text(f, f"{self.tax_pending}% Tax")
            if hit:
                log(f"  tax rate -> {self.tax_pending}%")
                self.select_row(f, hit[0], hit[1])
                return True
        if self.handle_government(f):
            return True
        # Only trust tech names when the science advisor is actually asking.
        science_menu = menus.read_science_menu(f)
        techs = science_menu[1] if science_menu else []
        if techs:
            names = [t for t, _, _ in techs]
            director=getattr(self,'exploration_director',None)
            sea_goal=bool(director and director.report and director.report['state'] in ('complete','blocked')
                          and director.report['sea_frontiers'] and director.report['coastal_cities'])
            pick = strategy.pick_tech(names,getattr(self,'bot_profile','standard'),
                                     exploration_goal='sea' if sea_goal else None)
            goal = (None if getattr(self,'bot_profile','standard') in ('science','army-aggressive','surprise-attack')
                    else (self.strategist.plan or {}).get("research_goal"))
            if goal:
                if goal in names:
                    pick = goal
                else:
                    on_way = [n for n in names if n in strategy._ancestors(goal, strategy._prereqs())]
                    if on_way:
                        pick = on_way[0]
            if self.brain and self.brain_scope == "all" and not goal:
                s = self.snap(max_age=0)
                me = self.my_civ(s) if s else None
                if s is not None and me is not None:
                    state = brain.describe_empire(s, me, None, {
                        "Our research plan suggests": pick,
                        "Plan order": ", ".join(strategy.TECH_PLAN[:12])})
                    pick, why, source = self.brain.ask(
                        "Which technology should we research next?", state, names, pick)
                    log(f"  brain ({source}): research {pick}  ({why})")
            _, y, x = next(t for t in techs if t[0] == pick)
            if self.researching == "Monarchy" and "Monarchy" not in names:
                self.monarchy_known = True
            log(f"  research: {pick}   (options: {', '.join(names)})")
            self.researching = pick
            self.select_item(f, techs, pick, reader=menus.read_science_menu)
            return True
        return False

    def screen_says(self, f, *phrases):
        """True if any phrase appears in the screen's black or white text."""
        for ink in (BLACK, (235, 235, 235)):
            text = " ".join(t for _, _, t in menus.rows(f, ink=ink))
            if any(p in text for p in phrases):
                return True
        return False

    def handle_government(self, f):
        menu = menus.read_government_menu(f)
        if menu is None:
            return False
        _, items = menu
        pick = strategy.pick_government([name for name, _, _ in items])
        if pick is None:
            return False
        if not self.government_guard.allow((self.last_year, tuple(n for n, _, _ in items))):
            log("Government menu did not accept the choice - stopping input.")
            self.snapshot("government_stalled")
            raise BotStop("government_stalled")
        log(f"  new government: {pick}")
        if not self.select_item(f, items, pick, reader=menus.read_government_menu):
            return True
        if menus.read_government_menu(self.grab()) is None:
            # A closed dialog alone is not proof of the selected government.
            verified=False
            for _ in range(12):
                state=self.snap(max_age=0)
                me=self.my_civ(state) if state else None
                if state is not None and me is not None and state.government(me)==pick:
                    verified=True
                    break
                time.sleep(.15)
            if not verified:
                self.snapshot('government_unverified')
                raise BotStop('government_unverified')
            log(f'  Government verified from game state: {pick}')
            self.government_guard = diplomacy.ProgressGuard()
            self.want_revolution = False
            self.revolution_done = True
            if self.recorder:
                self.recorder.event("government_choice", selected=pick, source="rules",
                                    turn=len(self.turns_seen),verified_by='decoded_government')
        return True

    def select_item(self, f, items, target, reader=None):
        """Pick `target` from a production-style list [(name, y, x)] with the
        keyboard: find which listed row carries the cyan highlight bar, then
        press Up/Down the right number of ITEMS (rows can be 8 or 6 pixels
        apart depending on the font) and Enter. Count physical rows so an
        unreadable intermediate item cannot shorten the navigation."""
        def highlight(frame, choices):
            if reader in (menus.read_government_menu,menus.read_science_menu):
                label='Government' if reader is menus.read_government_menu else 'Science Advisor'
                title=menus.find_text(frame,label,ink=(235,235,235))
                bounds=menus.dialog_bounds(frame,title[1],title[0]) if title else None
                if bounds is None:return None
                return production.highlighted_item(frame,choices,bounds=bounds)
            return production.highlighted_item(frame,choices)

        cur = highlight(f, items)
        if cur is None and reader in (menus.read_government_menu,menus.read_science_menu):
            kind='Government' if reader is menus.read_government_menu else 'Science'
            log(f'  {kind} initial highlight absent; waiting for stable selection')
            # Government dialogs can open before any row has keyboard focus.
            # First wait for a stable named menu; one navigation key may
            # establish focus, but never confirm a row we cannot observe.
            signature=tuple(items)
            for _ in range(2):
                time.sleep(.15)
                f=self.grab()
                menu=reader(f)
                if menu is None or tuple(menu[1])!=signature:return False
                cur=highlight(f,menu[1])
            if cur is not None:
                log(f'  {kind} highlight appeared during rendering wait')
            if cur is None:
                log(f'  {kind} menu has no selected row; initializing keyboard focus')
                self.press('down')
                for _ in range(10):
                    time.sleep(.15)
                    f=self.grab()
                    menu=reader(f)
                    if menu is None or tuple(menu[1])!=signature:return False
                    cur=highlight(f,menu[1])
                    if cur is not None:break
        if cur is None:
            menu_kind = 'government' if reader is menus.read_government_menu else 'science' if reader is menus.read_science_menu else 'production'
            log(f"  {menu_kind.title()} highlight could not be read - stopping input.")
            self.snapshot("menu_unknown")
            raise BotStop(menu_kind + "_highlight_unknown")
        want = next(i for i, it in enumerate(items) if it[0] == target)
        steps = production.navigation_steps(items, cur, want)
        if steps is None:
            log("  Production rows have inconsistent spacing - stopping input.")
            self.snapshot("menu_spacing")
            raise BotStop("production_row_spacing_unknown")
        for _ in range(abs(steps)):
            self.press("down" if steps > 0 else "up")
            time.sleep(0.08)
        # Verify arrow keys moved the bar before committing with Enter.
        current = self.grab()
        menu = (reader or production.read_menu)(current)
        selected = highlight(current, menu[1]) if menu else None
        for _ in range(10):
            if selected is not None and menu[1][selected][:2] == items[want][:2]:
                break
            if menu is None:
                return False
            time.sleep(.15)
            current = self.grab()
            menu = (reader or production.read_menu)(current)
            selected = highlight(current, menu[1]) if menu else None
        # Unrelated OCR rows can appear/disappear as their ink changes. Verify
        # the selected name AND physical row instead of comparing list indexes.
        if (selected is None or menu[1][selected][:2] != items[want][:2]):
            log(f"  Production highlight did not reach {target}; not confirming it.")
            return False
        self.press("enter")
        self.wait_change(current, 2.5, menu_reader=reader or production.read_menu)
        return True

    def close_committed_production(self, frame, city, pick):
        """Bounded recovery of an already-committed project, never a new choice.

        Escape can leave a required production prompt open. Space is also a
        menu confirmation key; use it only with fresh memory and highlight
        agreement. Require two recognizable non-menu frames for UI departure.
        """
        current=frame
        for key in ('esc','space'):
            menu=production.read_menu(current)
            fresh=self.snap(max_age=0)
            status,evidence=experiments.verify_production(
                fresh,self.my_civ(fresh) if fresh else None,city,pick)
            selected=production.highlighted_item(current,menu[1]) if menu else None
            if (status!='verified' or menu is None or menu[0].casefold()!=city.casefold()
                    or selected is None or menu[1][selected][0]!=pick):
                return current,menu
            if getattr(self,'recorder',None):
                self.recorder.event('production_menu_recovery',city=city,unit=pick,key=key,
                                    production_verified=evidence,highlight_verified=True)
            self.press(key)
            stable=0
            for _ in range(10):
                time.sleep(.15)
                current=self.grab();menu=production.read_menu(current)
                departed=(menu is None and (current.is_city_screen() or
                          (current.is_map_view() and not current.has_popup())))
                stable=stable+1 if departed else 0
                if stable>=2:return current,None
            # An unreadable/transitional screen is not permission to confirm.
            if menu is None:
                self.snapshot('production_departure_unverified',frame=current)
                raise BotStop('production_departure_unverified')
        self.snapshot('committed_production_menu_still_open',frame=current)
        return current,menu

    def select_row(self, f, y, x=None):
        """Pick the list-menu row whose text starts at `y` using the keyboard.

        Clicking items is unreliable in Civ (it can open the help page
        instead), so find the highlighted row, press Up/Down to reach the
        target, then Enter. Menu rows are 8 pixels apart. Only the menu's
        own columns are searched for the highlight bar: cyan city names
        and units on the map must not be mistaken for it.
        """
        a = np.asarray(f.img, dtype=np.int16)
        x0, x1 = (max(x - 12, 0), min(x + 150, 320)) if x is not None else (0, 320)
        cyan = ((a[:, x0:x1, 0] < 120) & (a[:, x0:x1, 1] > 200) &
                (a[:, x0:x1, 2] > 200))
        bands = {yy: int(cyan[yy:yy + 8].sum())
                 for yy in range(max(y % 8, y - 8 * 12), min(192, y + 8 * 13), 8)}
        hl = max(bands, key=bands.get)
        if bands[hl] < 60:
            hl = y           # no highlight found: assume it's already there
        steps = round((y - hl) / 8)
        for _ in range(abs(steps)):
            self.press("down" if steps > 0 else "up")
            time.sleep(0.08)
        self.press("enter")
        self.wait_change(f, 1.5)

    def click_and_wait(self, f, x, y):
        winio.click(self.hwnd, x, y)
        self.wait_change(f, 1.5)

    def handle_city_name(self, frame):
        dialog=menus.city_name_dialog(frame)
        if dialog is None:return False
        # Never send unit recovery orders into this text field.
        self.repeat=0;self.last_sig=None;self.moving_unit_id=None
        name=dialog['name']
        if not name:
            s=self.snap(max_age=0)
            if s is None:
                self.snapshot('city_name_memory_unavailable',frame=frame)
                raise BotStop('city_name_memory_unavailable')
            names={c['name'].casefold() for c in s.cities()}
            index=1
            while f'outpost {index}' in names:index+=1
            name=f'Outpost {index}'
            winio.type_text(name)
            time.sleep(.15)
            frame=self.grab()
            typed=menus.city_name_dialog(frame)
            if typed is None or typed['name'].casefold()!=name.casefold():
                self.snapshot('city_name_text_unverified',frame=frame)
                raise BotStop('city_name_text_unverified')
        if not re.fullmatch(r'[A-Za-z0-9 .\'-]{1,13}',name):
            self.snapshot('city_name_text_unverified',frame=frame)
            raise BotStop('city_name_text_unverified')
        log(f'  City name: confirming {name}')
        if getattr(self,'recorder',None):self.recorder.event('city_name_confirmation',
            name=name,turn=len(self.turns_seen),verification='text_verified_not_city_foundation_confirmed')
        self.press('enter')  # shared semantic Enter guard bounds unchanged retries
        self.wait_change(frame,1.5)
        return True

    def handle_unknown_city(self, frame):
        dialog=menus.unknown_city_dialog(frame)
        if dialog is None:return False
        self.selection_lease=None;self.unit_readiness_wait=None
        self.want_change=False
        self.selection_acquired(resolved=False)
        if getattr(self,'recorder',None):
            self.recorder.event('find_city_rejected',city=dialog['name'],turn=len(self.turns_seen))
        self.press('esc')
        for _ in range(10):
            time.sleep(.1)
            current=self.grab()
            if menus.unknown_city_dialog(current) is None:return True
        self.snapshot('unknown_city_cancel_stalled',frame=current)
        raise BotStop('unknown_city_cancel_stalled')

    def handle_popup(self, f):
        if self.handle_unknown_city(f):return
        if self.handle_worker_notice(f):return
        if self.handle_city_name(f):return
        if self.handle_emissary(f):
            return
        if f.is_technology_notice():
            if not hasattr(self,'technology_notice_guard'):
                self.technology_notice_guard=diplomacy.ProgressGuard()
            bounds=menus.dialog_bounds(f,90,85)
            if not self.technology_notice_guard.allow(f.img.crop(bounds).tobytes()):
                self.snapshot('technology_notice_stalled',frame=f)
                raise BotStop('technology_notice_stalled')
            self.note_popup_text(f)
            self.press('enter')
            self.wait_change(f,1.5)
            return
        # Menus we understand get a real choice; everything else (city
        # names, advisor notes) gets the game's highlighted default.
        if self.handle_menus(f):
            return
        # "We have signed a peace treaty with the X!  Cancel action. /
        # Break treaty."  Existing profiles cancel; surprise orders need authorization.
        # Stop a cancelled unit
        # from retrying the same move (which would bring the prompt back).
        hit = (menus.find_text(f, "Cancel action") or
               menus.find_text(f, "Break treaty") or
               menus.find_text(f, "peace treaty with"))
        if hit:
            if self.handle_surprise_treaty(f):
                return
            log("  treaty: unit tried to enter a peaceful neighbour - cancelling")
            # Remember that square so routes go around it for a while.
            d = next((d for d, key in DIRS.items() if key == self.last_key), None)
            if d and self.last_map_pos:
                sq = ((self.last_map_pos[0] + d[0]) % terrain.W,
                      self.last_map_pos[1] + d[1])
                self.blocked[sq] = len(self.turns_seen)
            # "Cancel action" is the highlighted first option: Enter picks it.
            self.press("enter")
            self.wait_change(f, 1.0)
            self.treaty_block = True
            return
        self.note_popup_text(f)
        if self.verbose:
            self.snapshot("popup")
        self.press("enter")
        if not self.wait_change(f, 1.5):
            self.press("space")
            self.wait_change(f, 1.0)

    # -- units
    def handle_worker_notice(self,frame):
        """Cancel one verified informational error, then observe actual recovery."""
        visible=worker_notice.signature(frame)
        context=getattr(self,'worker_order_pending',None)
        state=None;me=None
        if context:
            state=self.snap(max_age=0);me=self.my_civ(state) if state else None
            if state is None or me is None or state.native_turn!=context['native_turn'] or time.monotonic()-context['issued']>15:
                self.worker_order_pending=None;context=None
        hidden=bool(not visible and context and worker_notice.hidden_rejection(state,me,UnitInfo(frame.panel_lines()),context,time.monotonic()))
        if not visible and not hidden:return False
        self.selection_lease=None;self.unit_readiness_wait=None
        if context:
            self.bad_jobs.add((tuple(context['location']),context['job']))
            self.worker_jobs.pop(context['unit_id'],None)
            if getattr(self,'recorder',None):self.recorder.event('worker_job_rejected',
                turn=len(self.turns_seen),reason='civilization_note',**context)
        if getattr(self,'recorder',None):self.recorder.event('worker_notice_cancel',
            turn=len(self.turns_seen),visible=bool(visible),hidden_worker_context=hidden,key='esc')
        # Escape cannot order the underlying unit or accept a treaty choice.
        self.press('esc')
        end=time.monotonic()+3
        while time.monotonic()<end:
            if self.should_stop():return True
            time.sleep(.15)
            current=self.grab();state=self.sync_game_clock(stop_at_limit=True)
            me=self.my_civ(state) if state else None
            note=worker_notice.signature(current)
            still_hidden=bool(context and state is not None and me is not None and
                worker_notice.hidden_rejection(state,me,UnitInfo(current.panel_lines()),context,time.monotonic()))
            if not note and not still_hidden:
                self.worker_order_pending=None;self.pending_job=None
                self.unit_readiness_wait=None
                if getattr(self,'recorder',None):self.recorder.event('worker_notice_recovered',
                    turn=len(self.turns_seen),native_turn=getattr(state,'native_turn',None),
                    selected_unit_id=state.selected_unit_id(me) if state is not None and me is not None else None)
                return True
        self.snapshot('worker_notice_stalled',frame=current)
        raise BotStop('worker_notice_stalled')

    def locate_active(self):
        """Return (frames, (col,row) of blinking unit or None, city tiles)."""
        fr = self.frames(6, 0.06)
        self.identity_map_image=fr[-1].img
        # Count changed pixels per map tile. The active unit blinks its
        # whole tile; animated water only changes a few pixels.
        pos,self.identity_marker=unit_selection.marker([g.img for g in fr])
        # A short sample can fit entirely inside one blink phase. Extend it
        # only when needed; preserve the entire burst for diagnosis.
        if pos is None:
            fr += self.frames(6,0.06)
            pos,self.identity_marker=unit_selection.marker([g.img for g in fr])
        self.identity_map_image=fr[-1].img
        cities = set()
        for g in fr:
            for r in range(ROWS):
                for c in range(COLS):
                    if g.is_city_tile(c, r):
                        cities.add((c, r))
        return fr, pos, cities

    def save_identity_evidence(self, reason, frames, snapshot=None, me=None, terminal=False):
        """Save pre-recovery evidence locally, bounded to eight bundles/run."""
        count=getattr(self,'identity_evidence_count',0)
        if count>=8 and not terminal:return
        if not terminal:self.identity_evidence_count=count+1
        folder=Path(LOG_DIR)/('identity-terminal' if terminal else f'identity-{count:02d}-{reason}')
        folder.mkdir(parents=True,exist_ok=True)
        panels=[]
        for i,f in enumerate(frames):
            f.img.save(folder/f'frame-{i:02d}.png')
            panels.append(f.panel_lines())
        data=dict(schema_version=1,reason=reason,turn=len(self.turns_seen),
                  panels=panels,marker=getattr(self,'identity_marker',None),
                  matching=getattr(self,'identity_matching',None),civ=me,
                  timing=getattr(self,'identity_timing',None),
                  memory_before=getattr(self,'identity_memory_before',None),
                  frame_times=[getattr(f,'captured_at',None) for f in frames])
        if snapshot is not None and me is not None:
            data['units']=snapshot.units(me)
            data['cities']=snapshot.cities()
            if hasattr(snapshot,'selection_signature'):
                selection=snapshot.selection_signature()
                data['selection_signature_hex']=selection.hex() if selection is not None else None
                data['selected_unit_id']=snapshot.selected_unit_id(me)
            if hasattr(snapshot,'field'):
                raw=snapshot.field('units')[me*128*12:(me+1)*128*12]
                data['raw_own_unit_slots_hex']=raw.hex()
        if terminal and isinstance(getattr(snapshot,'raw',None),bytes):
            (folder/'snapshot.bin').write_bytes(snapshot.raw)
        experiments.write_json(folder/'selection.json',data)
        if getattr(self,'recorder',None):
            self.recorder.event('unit_identity_evidence',reason=reason,path=str(folder),turn=len(self.turns_seen))

    def terrain_selection_position(self,s,me,info):
        """Recover viewport position without guessing an ID or reading hidden tiles."""
        if (getattr(self,'state',None) is None or not hasattr(s,'explored')
                or not hasattr(s,'selected_unit_id') or not hasattr(s,'civ_id')
                or s.civ_id(info.civ)!=me):return None
        roster=unit_registry.UnitRegistry();roster.refresh(s.units(me))
        units=[u for u in roster.candidates(me,info.type,info,s.cities()) if u['id']==s.selected_unit_id(me)]
        if len(units)!=1:return None
        world=terrain.read_map(self.state)
        if world is None:return None
        known={(x,y):'L' if world.is_land(x,y) else 'W' for x in range(80) for y in range(50) if s.explored(me,x,y)}
        frame=self.identity_frames[-1]
        aligned=unit_selection.terrain_selected_position(units[0],frame.terrain_grid(),known)
        if aligned:
            self.identity_terrain_alignment=dict(aligned,unit_id=units[0]['id'])
            return aligned['position']
        return None

    def read_unit_selection(self):
        """Bracket one screen burst with fresh memory and panel observations."""
        start=time.monotonic()
        self.identity_verified_selection=None
        self.identity_matching=None
        self.identity_terrain_alignment=None
        before=self.grab()
        info=UnitInfo(before.panel_lines())
        s0=self.snap(max_age=0)
        me=self.my_civ(s0) if s0 is not None else None
        if getattr(self,'unit_readiness_enabled',False):
            before,info,s0,me,readiness=self.wait_unit_readiness(before,info,s0,me)
            if readiness!='ready':
                self.selection_lease=None
                self.identity_frames=[before];self.identity_map_image=before.img
                self.identity_marker=dict(reason='unit_readiness_pending',readiness=readiness)
                return info,[],None,set(),s0,me,'unit_readiness_pending'
        sig0=unit_selection.memory_signature(s0,me) if me is not None else None
        self.identity_memory_before=(dict(units=s0.units(me),cities=s0.cities()) if me is not None else None)
        if getattr(self,'quick_selection_enabled',False):
            result=self.try_quick_selection(before,info,s0,me,sig0)
            if result is not None:return result
            self.selection_lease=None
        if getattr(self,'recorder',None):
            self.recorder.event('selection_full_burst',turn=len(self.turns_seen))
        fr,pos,cities=self.locate_active()
        s=self.snap(max_age=0)
        after=self.grab()
        self.identity_timing=dict(start_monotonic=start,end_monotonic=time.monotonic())
        if self.identity_timing['end_monotonic']-start > 10:
            # Matching pictures after a long pause are not a fresh observation.
            self.selection_lease=None
            if getattr(self,'recorder',None):
                self.recorder.event('selection_observation_expired',
                    turn=len(self.turns_seen),seconds=self.identity_timing['end_monotonic']-start)
            raise GameTurnChanged()  # main loop reacquires without sending a key
        frames=[before]+fr+[after]
        reason=None
        signature=unit_selection.panel_signature(info)
        if not info.valid or any(not f.is_map_view() or f.has_popup() or
                unit_selection.panel_signature(UnitInfo(f.panel_lines()))!=signature for f in frames):
            reason='selection_changed'
        elif not unit_selection.view_stable([f.img for f in frames]):
            reason='viewport_changed'
        elif s is None or me is None:
            reason='memory_unavailable'
        elif unit_selection.memory_signature(s,me)!=sig0:
            reason='memory_changed'
        self.identity_frames=frames
        if (reason is None and pos is not None
                and hasattr(s,'selection_signature') and s.selection_signature() is not None
                and hasattr(s,'selected_unit_id') and s.selected_unit_id(me) is not None):
            # A stable native selector identifies the slot; a visible blink
            # locates it in this viewport even when no city is on screen.
            self.identity_verified_selection=(unit_selection.memory_signature(s,me),signature,pos)
        if reason is None and pos is None:
            pos=unit_selection.anchored_selected_position(s,me,info,cities)
            if pos is not None:
                self.identity_marker=dict(reason='memory_selection_city_anchors',position=pos)
            if pos is None:
                pos=self.terrain_selection_position(s,me,info)
        return info,fr,pos,cities,s,me,reason

    def wait_unit_readiness(self,frame,info,s,me):
        """Bounded, no-input refresh while the player has no readable unit."""
        started=time.monotonic();native=getattr(s,'native_turn',None)
        waiting=False
        def finish(reason):
            if waiting and getattr(self,'recorder',None):
                self.recorder.event('unit_readiness_result',turn=len(self.turns_seen),
                    reason=reason,seconds=time.monotonic()-started,
                    native_turn=getattr(s,'native_turn',None),panel=info.lines[:7])
            return frame,info,s,me,reason
        while True:
            if self.should_stop():return finish('stop_requested')
            if not frame.is_map_view() or frame.has_popup():
                self.unit_readiness_wait=None
                return finish('scene_changed')
            if not info.valid and frame.end_of_turn():
                self.unit_readiness_wait=None
                return finish('end_of_turn')
            state=unit_readiness.classify(info,s,me)
            if state=='ready':
                self.unit_readiness_wait=None
                return finish('ready')
            clock=getattr(self,'game_clock',None)
            if clock is not None and native is not None and clock.current!=native:
                s=self.sync_game_clock(snapshot=s,stop_at_limit=True)
                self.unit_readiness_wait=None
                return finish('native_turn_changed')
            now=time.monotonic()
            if not waiting:
                waiting=True;self.selection_lease=None
                previous=getattr(self,'unit_readiness_wait',None)
                if previous is None or previous[0]!=native:self.unit_readiness_wait=(native,now)
                if getattr(self,'recorder',None):self.recorder.event('unit_readiness_wait',
                    turn=len(self.turns_seen),native_turn=native,reason=state,panel=info.lines[:7],
                    selector=s.selection_diagnostics(me) if s is not None and hasattr(s,'selection_diagnostics') and me is not None else None)
            if now-self.unit_readiness_wait[1]>=unit_readiness.STALL_SECONDS:
                self.snapshot('unit_readiness_timeout',frame=frame)
                finish('timeout')
                raise BotStop('unit_readiness_timeout')
            if now-started>=unit_readiness.PASS_SECONDS:return finish('pending')
            time.sleep(unit_readiness.POLL_SECONDS)
            s=self.sync_game_clock(stop_at_limit=True)
            me=self.my_civ(s) if s is not None else None
            frame=self.grab();info=UnitInfo(frame.panel_lines())
            if getattr(s,'native_turn',None)!=native:
                self.unit_readiness_wait=None
                return finish('native_turn_changed')

    def try_quick_selection(self,before,info,s0,me,sig0):
        """Reuse only an exact unit lease, bracketed by fresh screen/memory."""
        lease=getattr(self,'selection_lease',None)
        if lease is None or s0 is None or me is None:return None
        def cities(frame):
            return {(c,r) for r in range(ROWS) for c in range(COLS) if frame.is_city_tile(c,r)}
        start=time.monotonic();visible=cities(before)
        if not before.is_map_view() or before.has_popup():
            pos,reason=None,'dialog_or_scene_changed'
        else:
            pos,reason=lease.verify(s0,me,info,before.img,visible,start)
        if pos is not None:
            time.sleep(.06)
            after=self.grab();s=self.snap(max_age=0)
            if (not after.is_map_view() or after.has_popup()
                    or unit_selection.panel_signature(UnitInfo(after.panel_lines()))!=unit_selection.panel_signature(info)
                    or not unit_selection.view_stable([before.img,after.img])):
                pos,reason=None,'screen_changed_during_check'
            elif s is None or unit_selection.memory_signature(s,me)!=sig0:
                pos,reason=None,'memory_changed_during_check'
            else:
                visible=cities(after)
                confirmed,reason=lease.verify(s,me,info,after.img,visible,time.monotonic())
                if confirmed!=pos:pos=None
        if pos is None:
            self.selection_lease=None
            if getattr(self,'recorder',None):self.recorder.event('selection_quick_fallback',reason=reason,turn=len(self.turns_seen))
            return None
        self.identity_frames=[before,after];self.identity_map_image=after.img
        previous_uid=lease.uid
        lease.uid=s.selected_unit_id(me);lease.kind=info.type
        self.identity_marker=dict(reason='verified_identity_reuse',position=pos,unit_id=lease.uid)
        self.identity_timing=dict(start_monotonic=start,end_monotonic=time.monotonic())
        if getattr(self,'recorder',None):self.recorder.event('selection_quick_verified',
            turn=len(self.turns_seen),unit_id=lease.uid,civ=me,position=pos,
            seconds=time.monotonic()-start,lease_age=time.monotonic()-lease.created,
            previous_unit_id=previous_uid,cross_unit=previous_uid!=lease.uid)
        return info,[before,after],pos,visible,s,me,None

    def act(self, info, keys):
        """Try key choices in order until one changes the game state."""
        before = self.grab()
        for i, k in enumerate(keys):
            capital_site = None
            if k == 'b' and info.type == 'Settlers' and not self.can_found_city():
                log(f'  City founding withheld: location or {sites.MIN_DIST}-square spacing is not verified')
                continue
            # Every key is meant for THIS unit. If the game has moved on to
            # another unit (or a popup), stop: leftover keys would be applied
            # to the wrong unit (e.g. Settlers orders to a Phalanx).
            cur = self.grab()
            if not cur.is_map_view() or cur.has_popup():
                return True
            now = UnitInfo(cur.panel_lines())
            if now.key() != info.key():
                return True
            uid = getattr(self, 'moving_unit_id', None)
            if uid is not None:
                selected_state=self.snap(max_age=0)
                selected_me=self.my_civ(selected_state) if selected_state is not None else None
                if (selected_me is not None and hasattr(selected_state,'selection_signature')
                        and selected_state.selection_signature() is not None
                        and selected_state.selected_unit_id(selected_me)!=uid):
                    if getattr(self,'recorder',None):
                        self.recorder.event('selection_changed_before_order',turn=len(self.turns_seen),planned_unit=uid)
                    return True  # Identical stack panels can hide a changed ID.
            if k in SETTLER_KEYS and now.type != "Settlers":
                continue
            direction = next((d for d, key in DIRS.items() if k == key), None)
            state = self.movement_state(uid) if direction is not None and uid is not None else None
            stack=getattr(self,'active_stack_candidates',{}) if state is not None else {}
            guard = getattr(self, 'rejected_moves', None)
            if state is not None and guard is not None and guard.blocked(
                    uid, state[:2], direction, len(self.turns_seen)):
                continue
            self.surprise_order = None
            if (direction is not None and state is not None and not stack
                    and getattr(self,'bot_profile','standard') in (surprise_attack.PROFILE,berzerker.PROFILE)):
                snapshot = self.snap(max_age=0)
                me = self.my_civ(snapshot) if snapshot is not None else None
                policy = getattr(self,'surprise_policy',None)
                reckless=getattr(self,'bot_profile','standard')==berzerker.PROFILE
                if me is not None and (policy is not None or reckless):
                    permitted = set(range(8))-{me} if reckless else {c for c,end in policy.authorized.items() if len(self.turns_seen)<end}
                    self.surprise_order = surprise_attack.order_context(snapshot,me,uid,state[:2],
                        ((state[0]+direction[0])%terrain.W,state[1]+direction[1]),len(self.turns_seen),permitted,
                        min_attack=1 if reckless else 3)
            self.last_key = k
            lease=getattr(self,'selection_lease',None)
            quick_order=((getattr(self,'identity_marker',None) or {}).get('reason')=='verified_identity_reuse' and lease is not None)
            self.quick_input_unit=(lease.civ,lease.uid,lease.state) if quick_order else None
            if k == 'b' and info.type == 'Settlers':
                snapshot = self.snap(max_age=0)
                me = self.my_civ(snapshot) if snapshot is not None else None
                if me is not None and not snapshot.cities(me):
                    unit = self.capital_settler(snapshot, me)
                    if unit is not None:
                        capital_site = (me, (unit['x'], unit['y']))
            try:
                if isinstance(k, tuple):
                    self.press(k[0], mods=k[1])
                else:
                    self.press(k)
            finally:
                self.quick_input_unit=None
            offensive=getattr(self,'campaign',None)
            destination=((state[0]+direction[0])%terrain.W,state[1]+direction[1]) if direction is not None and state is not None else None
            tracker=getattr(self,'village_tracker',None)
            if tracker is not None and destination in tracker.known:
                tracker.emit('tribal_hut_entry_input',max(0,len(self.turns_seen)-1),unit_id=uid,
                    target=destination,verification='key_sent_not_entry_confirmed')
                self.flush_village_events()
            direct=getattr(self,'city_assault',None)
            direct_shot=bool(direct and direct['unit_id']==uid and direct['target']==destination)
            campaign_shot=bool(destination is not None and offensive is not None and offensive.phase=='march'
                    and offensive.members.get(uid,{}).get('role')=='attacker'
                    and destination==campaign.location(offensive.target))
            if (direct_shot or campaign_shot) and getattr(self,'recorder',None):
                self.recorder.event('campaign_attack_order',turn=len(self.turns_seen),
                    unit_id=None if stack else uid,candidate_unit_ids=list(stack) if stack else [uid],
                    unit_type=state[4],origin=state[:2],target=destination,
                    mode='opportunistic' if direct_shot else 'campaign',
                    movement=state[2],verification='input_sent_not_combat_confirmed')
            if state is not None:
                # Cursor animation is not movement. Check the identified unit's
                # position/movement points, allowing combat and selection changes.
                end = time.monotonic() + 1.2
                while time.monotonic() < end:
                    time.sleep(.05 if getattr(self,'fast_controller',False) else .15)
                    cur = self.grab()
                    if not cur.is_map_view() or cur.has_popup():
                        return True
                    if stack:
                        changed=[candidate for candidate,previous in stack.items()
                                 if self.movement_state(candidate)!=previous]
                        if changed:
                            if len(changed)==1:
                                self.moving_unit_id=changed[0]
                                progress=getattr(self,'no_progress',None)
                                if progress is not None:
                                    progress.entries.pop((state[3],uid,state[4]),None)
                                if getattr(self,'recorder',None):self.recorder.event('stack_unit_resolved',
                                    turn=len(self.turns_seen),unit_id=changed[0],candidate_unit_ids=list(stack))
                            return True
                    after = self.movement_state(uid)
                    if after is None or after != state or UnitInfo(cur.panel_lines()).key() != info.key():
                        if after is not None and after[:2]!=state[:2] and guard is not None:
                            guard.succeeded(uid,state[:2],direction)
                        return True
                if guard is not None:
                    guard.reject(uid, state[:2], direction, len(self.turns_seen))
                    if getattr(self,'recorder',None):
                        self.recorder.event('route_edge_rejected',unit_id=uid,origin=state[:2],
                            target=destination,turn=len(self.turns_seen))
                    for name in ('exploration_map','siege_exploration'):
                        planner=getattr(self,name,None)
                        failure=planner.rejected(uid,state[:2],direction,len(self.turns_seen)) if planner else None
                        if failure and getattr(self,'recorder',None):
                            self.recorder.event('exploration_route_rejected',unit_id=uid,
                                origin=state[:2],turn=len(self.turns_seen),**failure)
                    log(f'  unit #{uid}: rejected move {direction} from {state[:2]}; trying another route')
                continue
            if capital_site is not None:
                self.capital_build_pending = capital_site
                self.wait_change(cur, 2.0)
                return True
            if self.wait_change(before, 1.2):
                if self.verbose:
                    log(f"  {info} -> {k}")
                return True
        return False

    def movement_state(self, uid):
        s = self.snap(max_age=0)
        if s is None:
            return None
        me = self.my_civ(s)
        if me is None:
            return None
        # Unit IDs are local to a civilization, not globally unique.
        u = next((u for u in s.units(me) if u['id'] == uid), None)
        return (u['x'], u['y'], u['moves'], u['civ'], u['type']) if u else None

    def can_found_city(self):
        """Recheck the real settler and all current cities before sending B."""
        s = self.snap(max_age=0)
        me = self.my_civ(s) if s else None
        if s is None or me is None or self.state is None:
            return False
        candidates = [u for u in s.units(me) if u['type'] == 'Settlers'
                      and u['moves'] > 0 and not u['busy'] and not u['fortified'] and not u.get('sentry')]
        uid = getattr(self, 'moving_unit_id', None)
        unit = next((u for u in candidates if u['id'] == uid), None)
        if unit is None and not s.cities(me) and len(candidates) == 1:
            unit = candidates[0]  # unique initial settler, even without a visual marker
        world = terrain.read_map(self.state)
        if unit is None or world is None:
            return False
        here = (unit['x'], unit['y'])
        return sites.valid(world, here, s.cities(), s.cities(me))

    def selection_retry(self, reason, info, snapshot, me):
        """Bound the whole acquisition attempt, even when failure reasons alternate."""
        now=time.monotonic()
        if not hasattr(self,'identity_acquisition_since'):
            self.identity_acquisition_since=getattr(self,'identity_unstable_since',now)
            if getattr(self,'recorder',None):
                self.recorder.event('unit_selection_retry_started',reason=reason,turn=len(self.turns_seen))
        elapsed=now-self.identity_acquisition_since
        if elapsed<15:return False
        if not getattr(self,'identity_wait_attempted',False):
            # Wait cycles the native selection without moving or fortifying a
            # unit. Require a fresh selector and matching roster/panel first.
            verified=False;uid=None;fresh=None
            if snapshot is not None and me is not None:
                frame=self.grab();fresh=self.snap(max_age=0)
                uid=fresh.selected_unit_id(me) if fresh is not None and me is not None and hasattr(fresh,'selected_unit_id') else None
                current=UnitInfo(frame.panel_lines())
                roster=unit_registry.UnitRegistry()
                if fresh is not None and me is not None:
                    roster.refresh(fresh.units(me))
                candidates=roster.candidates(me,current.type,current,fresh.cities() if fresh is not None else ())
                signature=lambda s:s.selection_signature() if s is not None and hasattr(s,'selection_signature') else None
                verified=(frame.is_map_view() and not frame.has_popup() and current.valid
                    and unit_selection.panel_signature(current)==unit_selection.panel_signature(info)
                    and signature(snapshot) is not None and signature(snapshot)==signature(fresh)
                    and hasattr(fresh,'civ_id') and fresh.civ_id(current.civ)==me
                    and any(u['id']==uid for u in candidates))
            self.identity_wait_attempted=True
            if verified:
                self.save_identity_evidence('selection_retry_before_wait',getattr(self,'identity_frames',[]),fresh,me)
                if getattr(self,'recorder',None):
                    self.recorder.event('unit_selection_wait_recovery',reason=reason,unit_id=uid,
                        turn=len(self.turns_seen),elapsed_seconds=round(elapsed,2))
                log(f'  unit selection stalled ({reason}); cycling once with Wait')
                self.press('w')
                self.identity_wait_sent=True
                self.identity_wait_at=time.monotonic()
                self.repeat=0;self.last_sig=None
                return True
        expired=now>=max(self.identity_acquisition_since+30,getattr(self,'identity_wait_at',self.identity_acquisition_since)+15)
        if expired or not getattr(self,'identity_wait_sent',False):
            # Mark a successful first Wait separately from merely attempting it.
            self.save_identity_evidence(reason,getattr(self,'identity_frames',[]),snapshot,me,terminal=True)
            self.save_recent_frames('unit_selection_stalled')
            raise BotStop('unit_selection_unstable')
        return False

    def selection_acquired(self,resolved=True):
        self.repeat=0;self.last_sig=None
        self.exhausted_tries=0;self.exhausted_sig=None
        if resolved and getattr(self,'identity_wait_attempted',False) and getattr(self,'recorder',None):
            self.recorder.event('unit_selection_recovered',turn=len(self.turns_seen))
        for name in ('identity_unstable_since','identity_acquisition_since','identity_wait_attempted','identity_wait_sent','identity_wait_at','identity_tail_seen'):
            if hasattr(self,name):delattr(self,name)

    def handle_unit(self, info):
        self.moving_unit_id = None
        self.city_assault=None
        info,fr,pos,cities,s,me,selection_error=self.read_unit_selection()
        self.active_stack_candidates={}
        self.unresolved_stack=[]
        if selection_error:
            if selection_error=='unit_readiness_pending':
                return  # next top-level step handles a new turn, menu or stop
            # Reacquire next tick without sending an order based on old text.
            self.repeat=0;self.last_sig=None
            # A popup/empty panel observed during the burst belongs to the
            # next step's UI handlers, not a continuous bad unit selection.
            latest=self.identity_frames[-1] if self.identity_frames else None
            if latest is not None and (not latest.is_map_view() or latest.has_popup()
                    or not UnitInfo(latest.panel_lines()).valid):
                self.selection_acquired(resolved=False)
                return
            if latest is not None and selection_error=='selection_changed':
                tail=unit_selection.panel_signature(UnitInfo(latest.panel_lines()))
                if (tail!=unit_selection.panel_signature(info) and len(self.identity_frames)>=3
                        and all(unit_selection.panel_signature(UnitInfo(f.panel_lines()))==tail
                                for f in self.identity_frames[-3:])):
                    # An exhausted unit really can advance during a burst.
                    # Allow reacquisition once per tail, without clearing the
                    # shared deadline for mixed capture/location failures.
                    if unit_selection.exhausted(info) and tail!=getattr(self,'identity_tail_seen',None):
                        self.identity_tail_seen=tail
                        if not hasattr(self,'identity_acquisition_since'):
                            self.identity_acquisition_since=time.monotonic()
                        if hasattr(self,'identity_unstable_since'):del self.identity_unstable_since
                        return
            self.selection_retry(selection_error,info,s,me)
            return
        if unit_selection.exhausted(info):
            # This is a selection-advance operation, never a military order.
            sig=(unit_selection.panel_signature(info),pos)
            tries=getattr(self,'exhausted_tries',0)+1 if sig==getattr(self,'exhausted_sig',None) else 1
            self.exhausted_sig=sig;self.exhausted_tries=tries
            if tries>3:
                self.save_identity_evidence('exhausted_selection',self.identity_frames,s,me)
                raise BotStop('exhausted_selection_stalled')
            self.press('space')
            self.repeat=0;self.last_sig=None
            return
        self.exhausted_tries=0;self.exhausted_sig=None
        if self.treaty_block:
            self.treaty_block = False
            if info.type == "Settlers":
                self.settler_blocked()
            if self.heading:
                self.heading = (-self.heading[0], -self.heading[1])
            self.act(info, ["space", "s"])
            return
        self.last_pos = pos
        self.last_map_pos = None
        unit=None
        if s is not None and me is not None and pos is not None:
            self.identity_panel=info
            unit = self.active_map_pos(s, me, info.type, pos, cities)
            if unit:
                self.moving_unit_id = unit['id']
                self.last_map_pos = (unit["x"], unit["y"])
        if unit is None and s is not None and me is not None:
            recovered=self.terrain_selection_position(s,me,info)
            if recovered is not None:
                pos=recovered;self.identity_panel=info
                unit=self.active_map_pos(s,me,info.type,pos,cities)
                if unit:
                    self.moving_unit_id=unit['id'];self.last_pos=pos;self.last_map_pos=(unit['x'],unit['y'])
        if unit is not None:
            if (getattr(self,'quick_selection_enabled',False) and getattr(self,'selection_lease',None) is None
                    and not getattr(self,'active_stack_candidates',{}) and getattr(self,'unit_registry',None) is not None):
                self.selection_lease=quick_selection.Lease.create(s,me,unit,self.unit_registry,
                    self.identity_map_image,pos,time.monotonic(),
                    reuse_viewport=getattr(self,'reuse_viewport_across_units',False))
            self.selection_acquired()
            guard=getattr(self,'no_progress',None)
            if guard is None:self.no_progress=guard=movement.NoProgress()
            if not getattr(self,'active_stack_candidates',{}) and guard.observe(unit,len(self.turns_seen)):
                self.recover_unit(info,unit,pos,cities,guard)
                return
        else:
            reason=(getattr(self,'identity_matching',None) or {}).get('reason') or (getattr(self,'identity_marker',None) or {}).get('reason','identity_unresolved')
            if getattr(self,'repeat',0)==0:
                self.save_identity_evidence(reason,self.identity_frames,s,me)
            if self.selection_retry(reason,info,s,me):return
            if self.separate_unidentified_stack(info,s,me,pos,cities):
                return
            # Never fortify an unidentified unit. Even this fallback is bounded:
            # one no-orders attempt, then a diagnostic stop if it stays unchanged.
            sig=(info.key(),self.last_year,pos)
            self.repeat=getattr(self,'repeat',0)+1 if sig==getattr(self,'last_sig',None) else 0
            self.last_sig=sig
            if self.repeat>=4:
                if self.repeat>4:
                    self.snapshot('unit_identity_unresolved')
                    raise BotStop('unit_identity_unresolved')
                cur=self.grab()
                lines=cur.panel_lines()
                if cur.is_map_view() and not cur.has_popup() and len(lines)>=3 and UnitInfo(lines).key()==info.key():
                    self.press('space')
                return
            return  # Identity is unresolved: never fall through to military orders.
        if pos is not None and pos in cities and self.maybe_manage_city(info, pos):
            return
        t = info.type
        if t == "Settlers":
            keys = self.settler_plan(info, pos, cities, fr[-1])
        elif t in naval_exploration.SHIPS:
            keys=self.naval_order(s,me,unit)
        elif t in DEFENDERS or t in ATTACKERS:
            keys = self.military_plan(info, pos, cities, fr[-1])
        elif t in SENTRY:
            keys = ["s", "space"]
        else:
            log(f"unknown unit {info.raw_type!r}; skipping it")
            keys = ["space", "s"]
        if self.pending_job:
            uid, sq, what = self.pending_job
            self.pending_job = None
            if keys and keys[0] == self.JOB_KEYS[what] and                     UnitInfo(self.grab().panel_lines()).type == "Settlers":
                before = self.grab()
                state=self.snap(max_age=0);me=self.my_civ(state) if state else None
                if (me is None or not hasattr(state,'selected_unit_id')
                        or state.selected_unit_id(me)!=uid
                        or UnitInfo(before.panel_lines()).key()!=info.key()):
                    if getattr(self,'recorder',None):self.recorder.event('worker_selection_changed_before_job',
                        unit_id=uid,job=what,turn=len(self.turns_seen))
                    return
                previous=next((u for u in state.units(me) if u['id']==uid),None)
                if previous is None or (previous['x'],previous['y'])!=sq:return
                world=terrain.read_map(self.state)
                if world is not None and what=='irrigate' and what not in workers.possible_jobs(world,*sq):
                    self.bad_jobs.add((sq,what));self.worker_jobs.pop(uid,None)
                    if getattr(self,'recorder',None):self.recorder.event('worker_job_preflight_rejected',
                        turn=len(self.turns_seen),unit_id=uid,job=what,location=sq)
                    return
                self.worker_order_pending=dict(unit_id=uid,job=what,location=sq,civ=me,
                    native_turn=state.native_turn,issued=time.monotonic())
                self.press(keys[0]);time.sleep(.2)
                after_state=self.snap(max_age=0)
                current=next((u for u in after_state.units(me) if u['id']==uid),None) if after_state else None
                accepted=bool(current and previous and current['type']=='Settlers'
                    and (current.get('busy') or current.get('moves',0)<previous.get('moves',0)))
                if accepted:
                    self.worker_order_pending=None
                    if getattr(self,'recorder',None):self.recorder.event('worker_job_observed',
                        unit_id=uid,job=what,turn=len(self.turns_seen),busy=current.get('busy'),moves=current.get('moves'))
                    return
                if not self.wait_change(before, 1.2):
                    log(f"  worker #{uid}: can't {what} at {sq} - picking another job")
                    self.bad_jobs.add((sq, what))
                    self.worker_jobs.pop(uid, None)
                    keys = keys[1:]
                else:
                    return
        if not self.act(info, keys + ["space", "w"]):
            self.stuck += 1
            if self.stuck >= 3:
                log(f"unit not responding ({info}); saved {self.snapshot('unit')}")
                self.press("esc")
                self.stuck = 0

    def separate_unidentified_stack(self,info,s,me,pos,cities):
        """Move one anonymous stacked unit to a verified quiet neighboring tile.

        This is a selection probe, not a worker assignment or combat order.
        The actual ID is learned from fresh memory after the movement.
        """
        group=getattr(self,'unresolved_stack',())
        if s is None or me is None or pos is None or len(group)<2:return False
        here=(group[0]['x'],group[0]['y'])
        probe=(tuple(sorted(u['id'] for u in group)),here,len(getattr(self,'turns_seen',())))
        if probe==getattr(self,'last_stack_probe',None):return False
        if any((u['x'],u['y'])!=here for u in group):return False
        own=s.cities(me)
        if info.type!='Settlers' and any((c['x'],c['y'])==here for c in own):return False
        world=terrain.read_map(self.state)
        if world is None or not hasattr(s,'explored'):return False
        hostiles=[u for u in s.units() if u['civ']!=me and u.get('attack',0)>0]
        blocked={(c['x'],c['y']) for c in s.cities()}|{(u['x'],u['y']) for u in s.units()}
        for direction,key in DIRS.items():
            target=((here[0]+direction[0])%80,here[1]+direction[1])
            if (not 0<=target[1]<50 or target in blocked or not s.explored(me,*target)
                    or not world.is_land(*target)
                    or any(terrain.dist(target,(u['x'],u['y']))<=2 for u in hostiles)):continue
            self.moving_unit_id=min(u['id'] for u in group)
            self.last_stack_probe=probe
            self.active_stack_candidates={u['id']:(u['x'],u['y'],u['moves'],me,u['type']) for u in group}
            if getattr(self,'recorder',None):self.recorder.event('unit_stack_separation',
                candidate_unit_ids=list(self.active_stack_candidates),origin=here,target=target)
            self.act(info,[key])
            return True
        return False

    def recover_unit(self,info,unit,pos,cities,guard):
        """Park an identified stuck unit; animation alone never confirms recovery."""
        uid=unit['id'];turn=len(self.turns_seen)
        if guard.visits(unit)>guard.limit+3:
            self.snapshot('unit_recovery_unverified')
            raise BotStop('unit_recovery_failed')
        self.heading=None;self.pending_job=None
        for name in ('site_targets','worker_jobs','road_jobs','reinforce'):
            getattr(self,name,{}).pop(uid,None)
        getattr(self,'worker_ids',set()).discard(uid)
        # F is a fortress-building command for Settlers, not Fortify.
        keys=['f','space'] if unit['type'] in DEFENDERS|ATTACKERS else ['s','space']
        original=(unit['x'],unit['y'],unit['moves'])
        for key in keys:
            if guard.attempted(unit,key):continue
            frame=self.grab();s=self.snap(max_age=0)
            me=self.my_civ(s) if s else None
            if s is None or me is None or not frame.is_map_view() or frame.has_popup():return
            current=next((u for u in s.units(me) if u['id']==uid and u['type']==unit['type']),None)
            if current is None:return
            if current.get('fortified') or current.get('sentry') or current.get('busy') or current['moves']<=0:return
            if (current['x'],current['y'],current['moves'])!=original:return
            lines=frame.panel_lines()
            if len(lines)<3 or UnitInfo(lines).key()!=info.key():return
            selected=self.active_map_pos(s,me,info.type,pos,cities)
            if selected is None or selected['id']!=uid:return
            before_year=s.year
            action={'f':'fortify','s':'sentry','space':'no_orders'}[key]
            log(f"  STUCK UNIT #{uid} ({unit['type']}): trying {action}, with state verification")
            guard.attempt(unit,key)
            self.press(key)
            verified=False;reason='unchanged'
            for _ in range(8):
                time.sleep(.15)
                after=self.snap(max_age=0)
                if after is None:continue
                found=next((u for u in after.units(me) if u['id']==uid and u['type']==unit['type']),None)
                if found is None:
                    reason='unit_missing';break
                if found.get('fortified') or found.get('sentry') or found.get('busy'):
                    verified=True;reason='orders_changed';break
                if (found['x'],found['y'],found['moves'])!=original or after.year!=before_year:
                    verified=True;reason='movement_or_turn_changed';break
                cur=self.grab()
                if not cur.is_map_view() or cur.has_popup():
                    reason='popup_or_screen_change';break
            if getattr(self,'recorder',None):
                self.recorder.event('unit_loop_recovery',turn=turn,unit=uid,unit_type=unit['type'],
                    action=action,verified=verified,reason=reason)
            if verified:
                log(f"  unit #{uid}: recovery verified ({reason})")
                return
            if reason!='unchanged':return
        log(f"  unit #{uid}: recovery orders had no effect; stopping this attempt")
        self.snapshot('unit_recovery_failed')
        raise BotStop('unit_recovery_failed')

    def year_value(self):
        """Current year as a signed number (BC negative), or None."""
        if not self.last_year:
            return None
        n, era = self.last_year.split()
        return -int(n) if era == "BC" else int(n)

    def garrison_target(self, home):
        """Defenders to keep in a city. The capital (where the game is
        usually lost) always gets more: 2 from the start, 3 after 2000 BC.
        Other cities: 1 while expanding, 2 after 2500 BC."""
        year = self.year_value()
        if year is None:
            year = -4000
        # Under Despotism extra defenders cost nothing and keep order
        # (martial law), so be generous.
        if home and home == self.planner.capital:
            return 2 if year < -2000 else 3
        return 1 if year < -2500 else 2

    def needs_garrison(self, home, leaving_id=None):
        """Does this unit's home city need more fortified defenders?
        Counted from game memory when possible (defenders standing in the
        city, plus extra when enemies are near); otherwise our own tally."""
        s = self.snap()
        me = self.my_civ(s) if s else None
        target = self.garrison_target(home)
        if s is not None and me is not None:
            for city, near, defenders in self.threats(s, me):
                if city["name"] == home:
                    target = self.city_need(s, me, city, near)
                    if leaving_id is not None:
                        # A spare can leave even if other defenders are awake.
                        remaining = sum(u["id"] != leaving_id for u in defenders)
                        return remaining < target
                    # Without a reliable active ID, keep the conservative fallback.
                    fortified = sum(u["fortified"] for u in defenders)
                    return fortified < target
        return self.garrison.get(home, 0) < target

    def record_reinforcement(self, unit, destination, here, reason, arrived=False):
        """Measure existing defensive journeys without changing their orders."""
        uid=unit['id'];turn=len(getattr(self,'turns_seen',()))
        journeys=getattr(self,'reinforcement_journeys',{})
        old=journeys.get(uid)
        if arrived:
            if old and old['destination']==destination and getattr(self,'recorder',None):
                self.recorder.event('reinforcement_arrival',unit=uid,destination=destination,
                    turn=turn,elapsed_turns=turn-old['turn'],reason=old['reason'])
            journeys.pop(uid,None)
        elif not old or old['destination']!=destination:
            journeys[uid]=dict(destination=destination,turn=turn,reason=reason)
            if getattr(self,'recorder',None):
                self.recorder.event('reinforcement_departure',unit=uid,destination=destination,
                    turn=turn,origin=here,reason=reason)
        self.reinforcement_journeys=journeys

    def weak_city_target(self, s, me, here, exclude=None):
        """Nearest of our cities (within 10 squares) with fewer defenders
        than it needs - empty new cities first."""
        candidates=[]
        for index,(city, near, defenders) in enumerate(self.threats(s, me)):
            if city["name"] == exclude:
                continue
            short = self.city_need(s, me, city, near) - len(defenders)
            if short <= 0:
                continue
            d = self.map_dist(here, (city["x"], city["y"]))
            if d > 10:
                continue
            candidates.append(dict(key=[city['id'],city['x'],city['y']],city=city,
                empty_priority=int(bool(defenders)),distance=d,index=index))
        advisor=self.__dict__.get('defense_advisor');predictions=[]
        enabled=getattr(self,'experiment_variant','control')==defense_trial.VARIANT
        if advisor is not None:
            try:predictions=advisor.score(experiments.observe_empire(s,me))
            except (ValueError,TypeError,KeyError,OverflowError):pass
        choice,evidence=defense_trial.choose(candidates,predictions,enabled=enabled)
        if advisor is not None and getattr(self,'recorder',None) and candidates:
            token=(len(self.turns_seen),here,exclude,tuple(tuple(r['key']) for r in candidates))
            if token!=getattr(self,'last_defense_choice',None):
                self.last_defense_choice=token
                self.recorder.event('learned_reinforcement_choice',turn=len(self.turns_seen),elapsed_turns=max(0,len(self.turns_seen)-1),
                    policy=defense_trial.VERSION,origin=here,exclude=exclude,**evidence)
        return choice['city'] if choice else None

    def donor_should_wait(self,s,me,city,unit,destination):
        if not getattr(self,'donor_safety_experiment',False):return False
        city=city or dict(id=-1,name='unidentified donor')
        try:
            hostile={c for c in range(8) if c!=me and (c==0 or not s.diplomacy(me,c)['peace'])}
            evidence=donor_safety.assess(city,unit,s.units(),s.cities(),me,hostile,self.map_dist)
        except (OSError,ValueError,TypeError,KeyError,AttributeError):
            evidence=dict(available=False,veto=True,reason='donor_state_unavailable')
        enabled=getattr(self,'experiment_variant','control')==donor_safety.VARIANT
        held=enabled and evidence['veto']
        token=(len(self.turns_seen),unit['id'],city['id'],destination['id'],held)
        if getattr(self,'recorder',None) and token!=getattr(self,'last_donor_check',None):
            self.last_donor_check=token
            self.recorder.event('donor_safety_check',turn=len(self.turns_seen),elapsed_turns=max(0,len(self.turns_seen)-1),
                policy=donor_safety.VERSION,unit_id=unit['id'],city=city['name'],destination=destination['name'],enabled=enabled,held=held,**evidence)
        if held:log(f"  Donor safety: {unit['type']} #{unit['id']} stays in {city['name']} ({evidence['reason']})")
        return held

    def route_blocks(self, s, me):
        turn = len(self.turns_seen)
        self.blocked = {sq: t for sq, t in self.blocked.items() if turn - t < 20}
        blocked = set(self.blocked)
        # Civilian and reinforcement routes never enter foreign stacks/cities.
        blocked.update((c["x"], c["y"]) for c in s.cities() if c["owner"] != me)
        blocked.update((u["x"], u["y"]) for u in s.units() if u["civ"] != me)
        return blocked

    def march_keys(self, here, dest, pos, cities, frame, extra_blocked=()):
        s = self.snap(max_age=0)
        me = self.my_civ(s) if s else None
        world = terrain.read_map(self.state) if self.state is not None else None
        if world is not None and s is not None and me is not None:
            guard = getattr(self, 'rejected_moves', None)
            edges = guard.edges(getattr(self, 'moving_unit_id', None), len(self.turns_seen)) if guard else ()
            step = navigation.next_step(world, here, dest, self.route_blocks(s, me) | set(extra_blocked), blocked_edges=edges)
            # Do not replace a failed route with an unrelated exploration move.
            return [DIRS[step]] if step is not None else ["space"]
        return self.explore_keys(pos, frame, cities)

    def scout_shortage(self, s, me):
        """One shared explorer target for production and unit assignment."""
        if s is None or me is None:
            return 0
        alive = {u["id"] for u in s.units(me)
                 if u["type"] not in self.NON_COMBAT and u["defence"] > 0}
        self.scout_ids.intersection_update(alive)
        target = 2
        director=self.review_exploration(s,me)
        if director is not None:
            target=2 if director.report['land_frontiers'] else (1 if director.report['sea_frontiers'] else 0)
        return max(0, target - len(self.scout_ids))

    def need_scout(self, s, me, unit_type):
        # A produced Militia can volunteer immediately; waiting eight turns
        # used to turn intended scouts into permanent extra garrisons.
        return unit_type in DEFENDERS | ATTACKERS and self.scout_shortage(s, me) > 0

    def military_plan(self, info, pos, cities, frame):
        """Garrison first; spare units reinforce weak or empty cities; one
        scout only in the early game; everyone else stays home."""
        home = info.lines[3] if len(info.lines) > 3 else "?"
        turn = len(self.turns_seen)
        in_city = pos is not None and pos in cities
        s = self.snap(max_age=0)
        me = self.my_civ(s) if s else None
        unit = (self.active_map_pos(s, me, info.type, pos, cities)
                if s is not None and me is not None and pos is not None else None)
        here = (unit["x"], unit["y"]) if unit else None
        here_city = None
        if here and s is not None:
            here_city = next((c for c in s.cities(me) if (c["x"], c["y"]) == here), None)

        # The active unit can obscure the city's map sprite. A confirmed
        # memory position in our city must still trigger garrison protection.
        in_city = in_city or here_city is not None

        if unit and getattr(self,'bot_profile','standard')==berzerker.PROFILE:
            world=terrain.read_map(self.state)
            guard=getattr(self,'rejected_moves',None)
            choice=berzerker.attack_step(s,me,unit,world,guard.edges(unit['id'],turn) if guard else ()) if world else None
            if choice:
                step,target=choice
                if getattr(self,'recorder',None):self.recorder.event('berzerker_attack_plan',
                    turn=turn,unit_id=unit['id'],target=target,step=step,
                    verification='planned_not_combat_confirmed')
                return [DIRS[step]]
            return self.explore_keys(pos,frame,cities)
        if unit:
            security_order=self.security_order(s,me,unit,here_city,pos,cities,frame)
            if security_order is not None:return security_order
            transport_order=self.explorer_transport_order(s,me,unit,pos,cities,frame)
            if transport_order is not None:return transport_order
        offensive = self.refresh_campaign(s, me) if unit else None
        if unit and unit['id'] in getattr(self,'campaign_protected',set()):
            self.scout_ids.discard(unit['id'])
            self.reinforce.pop(unit['id'],None)
            return ['f']
        if unit and unit['type'] in exploration_director.SCOUTS and unit['id'] in self.scout_ids:
            if here_city:
                near=next((n for c,n,_ in self.threats(s,me) if c['id']==here_city['id']),[])
                remaining=sum(u['id']!=unit['id'] and u['type'] in DEFENDERS
                              for u in self.city_defenders(s,me,here_city))
                if remaining<self.scout_garrison_need(s,me,here_city,near,unit_id=unit['id']):
                    self.scout_ids.discard(unit['id'])
                    return ['f'] if unit['type'] in DEFENDERS else ['space']
            self.reinforce.pop(unit['id'],None)
            return self.explore_keys(pos,frame,cities)
        arrival_member = (offensive and getattr(offensive, 'attack_on_arrival', False)
                          and offensive.phase == 'march' and unit['id'] in offensive.members)
        if unit and info.type in campaign.SIEGE and not arrival_member:
            remaining=sum(u['id']!=unit['id'] and u['type'] in DEFENDERS
                          for u in self.city_defenders(s,me,here_city)) if here_city else 1
            if remaining>=1:
                assault=self.siege_city_attack(s,me,unit)
                if assault is not None:return [DIRS[assault]]
        if offensive and unit['id'] in offensive.members:
            self.scout_ids.discard(unit['id'])
            self.reinforce.pop(unit['id'], None)
            guard = getattr(self, 'rejected_moves', None)
            order = offensive.order(unit, guard.edges(unit['id'], turn) if guard else ())
            self.flush_campaign_events()
            if here_city and isinstance(order, tuple):
                remaining = sum(u['id'] != unit['id'] and u['type'] in DEFENDERS
                                for u in self.city_defenders(s, me, here_city))
                if remaining < (1 if info.type in campaign.SIEGE else offensive.needs.get(here_city['id'], 2)):
                    self.record_attacker_wait(unit,'home_guard_shortage',offensive)
                    return ['space']
            if order is not None:
                if order in ('wait','defer'):
                    self.record_attacker_wait(unit,'campaign_'+offensive.phase,offensive)
                return ([DIRS[order]] if isinstance(order, tuple) else
                        [{'fortify':'f','defer':'w'}.get(order,'space')])

        if unit and info.type in ATTACKERS:
            self.scout_ids.discard(unit['id'])
            self.reinforce.pop(unit['id'], None)
            if here_city:
                near = next((n for c, n, _ in self.threats(s, me) if c['id'] == here_city['id']), [])
                remaining = sum(u['id'] != unit['id'] and u['type'] in DEFENDERS
                                for u in self.city_defenders(s, me, here_city))
                if remaining < (1 if info.type in campaign.SIEGE else self.city_need(s, me, here_city, near)):
                    self.record_attacker_wait(unit,'home_guard_shortage')
                    return ['space']
            step = self.counterattack_step(s, me, unit)
            if step is not None:
                return [DIRS[step]]
            if info.type in campaign.SIEGE:
                step=self.deploy_siege(s,me,unit)
                if step is None:self.record_attacker_wait(unit,'no_eligible_city_approach_or_exploration_route')
                return [DIRS[step]] if step is not None else ['space']
            if here_city:
                self.record_attacker_wait(unit,'home_counterattack_reserve')
                return ['space']  # remain awake for next turn's threats
            ours = s.cities(me)
            if ours:
                home_city = min(ours, key=lambda c: self.map_dist(here, (c['x'], c['y'])))
                return self.march_keys(here, (home_city['x'], home_city['y']), pos, cities, frame)
            return ['space']

        # Militia volunteer before routine reinforcement assignments. Keep a
        # real defender home; threatened cities retain their full garrison.
        if unit and info.type == 'Militia' and (unit['id'] in self.scout_ids or
                                               self.need_scout(s, me, info.type)):
            keep = False
            if in_city:
                if here_city is None:
                    keep = True
                else:
                    near = next((n for c, n, _ in self.threats(s, me)
                                 if c['id'] == here_city['id']), [])
                    required = self.city_need(s, me, here_city, near) if near else 1
                    remaining = len([u for u in self.city_defenders(s, me, here_city)
                                     if u['id'] != unit['id']])
                    keep = remaining < required
            if not keep:
                bounty = self.barbarian_diplomat_step(s, me, unit)
                if bounty is not None:
                    return [DIRS[bounty]]
                self.reinforce.pop(unit['id'], None)
                if unit['id'] not in self.scout_ids:
                    log(f"  Militia #{unit['id']} heads out to explore")
                self.scout_ids.add(unit['id'])
                return self.explore_keys(pos, frame, cities) + ['space']

        # Preserve the city's required garrison before chasing a bounty.
        if unit and (not in_city or not self.needs_garrison(
                here_city["name"] if here_city else home, unit["id"])):
            bounty = self.barbarian_diplomat_step(s, me, unit)
            if bounty is not None:
                return [DIRS[bounty]]

        # Already marching somewhere?
        if unit and unit["id"] in self.reinforce:
            dest_name = self.reinforce[unit["id"]]
            dest = next((c for c in s.cities(me) if c["name"] == dest_name), None)
            if dest is None:
                self.reinforce.pop(unit["id"], None)
            elif (dest["x"], dest["y"]) == here:
                self.reinforce.pop(unit["id"], None)
                self.record_reinforcement(unit,dest_name,here,'arrival',arrived=True)
                log(f"  {info.type} reached {dest_name} - fortifying")
                return ["f"]
            else:
                return self.march_keys(here, (dest["x"], dest["y"]), pos, cities, frame)

        if in_city:
            city_name = here_city["name"] if here_city else home
            if self.needs_garrison(city_name, unit["id"] if unit else None):
                self.garrison[city_name] = self.garrison.get(city_name, 0) + 1
                if unit:
                    self.scout_ids.discard(unit["id"])   # defence comes first
                return ["f"]                       # dig in
            if unit and unit["id"] in self.scout_ids:
                return self.explore_keys(pos, frame, cities) + ["space"]
            if unit and info.type in DEFENDERS:
                weak = self.weak_city_target(s, me, here, exclude=city_name)
                if weak:
                    if self.donor_should_wait(s,me,here_city,unit,weak):return ['space']
                    self.reinforce[unit["id"]] = weak["name"]
                    self.record_reinforcement(unit,weak['name'],here,'weak_city')
                    log(f"  {info.type} leaves {city_name} to defend {weak['name']}")
                    return self.march_keys(here, (weak["x"], weak["y"]), pos, cities, frame)
            if unit and self.need_scout(s, me, info.type):
                self.scout_ids.add(unit["id"])
                log(f"  {info.type} #{unit['id']} from {city_name} heads out as the explorer")
                return self.explore_keys(pos, frame, cities) + ["space"]
            if (unit and info.type in DEFENDERS
                    and bot_profiles.army_profile(getattr(self,'bot_profile','standard'))):
                # Required garrisons were handled above. Keep a surplus escort
                # available for recruitment; fortified units receive no orders.
                return ['space']
            return ["f"]                         # home guard
        # In the field: the explorer keeps exploring (all game long); anyone
        # else heads for the nearest weak city (or home) and digs in there.
        if unit is None or unit["id"] in self.scout_ids:
            return self.explore_keys(pos, frame, cities) + ["space"]
        if self.need_scout(s, me, info.type):
            self.scout_ids.add(unit["id"])
            log(f"  {info.type} #{unit['id']} becomes the explorer")
            return self.explore_keys(pos, frame, cities) + ["space"]
        if unit and s is not None:
            weak = self.weak_city_target(s, me, here)
            ours = s.cities(me)
            dest = weak or (min(ours, key=lambda c: self.map_dist(here, (c["x"], c["y"])))
                            if ours else None)
            if dest:
                self.reinforce[unit["id"]] = dest["name"]
                self.record_reinforcement(unit,dest['name'],here,'weak_city' if weak else 'return_home')
                return self.march_keys(here, (dest["x"], dest["y"]), pos, cities, frame)
        return ["f"]

    def record_attacker_wait(self,unit,reason,offensive=None):
        if not getattr(self,'recorder',None):return
        turn=len(self.turns_seen);key=(unit['id'],unit['type'])
        prior=getattr(self,'attacker_waits',{});last=prior.get(key)
        streak=(last['streak']+1 if last and last['reason']==reason
                and last['turn']==turn-1 else 1)
        if last and last['turn']==turn and last['reason']==reason:return
        prior[key]=dict(turn=turn,reason=reason,streak=streak);self.attacker_waits=prior
        self.recorder.event('attacker_wait',turn=turn,unit_id=unit['id'],unit_type=unit['type'],
            position=(unit['x'],unit['y']),reason=reason,consecutive_turns=streak,
            target=campaign.location(offensive.target) if offensive and offensive.target else None,
            phase=offensive.phase if offensive else None)

    def campaign_hostiles(self, s, me):
        profile=getattr(self,'bot_profile','standard')
        targets=set()
        if profile==surprise_attack.PROFILE and hasattr(s,'explored'):
            if not hasattr(self,'surprise_policy'):
                self.surprise_policy=surprise_attack.Policy(random.getrandbits(64))
            active=getattr(self,'campaign',None)
            if active is not None and active.phase in ('assembly','march'):
                rival=active.target['owner']
                if self.surprise_policy.commit_campaign(rival,len(self.turns_seen),active.started):
                    if getattr(self,'recorder',None):self.recorder.event('surprise_campaign_committed',
                        rival=rival,turn=len(self.turns_seen),authorization_until=self.surprise_policy.authorized[rival])
            peaceful={c for c in range(1,8) if c!=me and s.diplomacy(me,c).get('peace')}
            targets,events=self.surprise_policy.update(me,len(self.turns_seen),
                surprise_attack.eligible_rivals(s,me,terrain.dist),peaceful)
            for event in events:
                log(f"  Surprise opportunity: rival {event['rival']}, authorized={event['authorized']}")
                if getattr(self,'recorder',None):self.recorder.event('surprise_attack_opportunity',**event)
        return bot_profiles.campaign_hostile(profile,me,s.diplomacy,targets)

    def handle_surprise_treaty(self, frame):
        context=getattr(self,'surprise_order',None)
        reckless=getattr(self,'bot_profile','standard')==berzerker.PROFILE
        if (getattr(self,'bot_profile','standard')!=surprise_attack.PROFILE and not reckless) or not context:
            return False
        self.surprise_order=None  # authorization cannot spill into another popup
        if context['turn']!=len(self.turns_seen):return False
        menu=surprise_attack.treaty_menu(frame)
        if menu is None:return False
        s=self.snap(max_age=0)
        me=self.my_civ(s) if s is not None else None
        policy=getattr(self,'surprise_policy',None)
        if me!=context['me'] or (policy is None and not reckless):return False
        permitted=set(range(8))-{me} if reckless else {c for c,end in policy.authorized.items() if len(self.turns_seen)<end}
        checked=surprise_attack.order_context(s,me,context['unit_id'],context['origin'],
            context['target'],len(self.turns_seen),permitted,min_attack=1 if reckless else 3)
        if checked!=context:return False
        if not self.select_item(frame,menu[1],'Break treaty',reader=surprise_attack.treaty_menu):
            return False
        log(f"  Surprise attack: treaty-break order against rival {context['rival']}")
        if getattr(self,'recorder',None):self.recorder.event('surprise_treaty_break_order',
            **context,verification='menu_order_not_combat_or_capture_confirmation')
        return True

    def refresh_campaign(self, s, me):
        if getattr(self,'bot_profile','standard')==berzerker.PROFILE:return None
        if s is None or me is None or getattr(self, 'state', None) is None:
            return None
        if (getattr(self,'bot_profile','standard') in ('builder','science','balanced')
                and getattr(getattr(self, 'campaign', None), 'phase', 'idle') == 'idle'
                and not bot_profiles.campaign_allowed(getattr(self, 'bot_profile', 'standard'),
                                                      s.cities(me), s.gold(me))):
            if getattr(self,'recorder',None) and getattr(self,'campaign_economy_logged',None)!=len(self.turns_seen):
                self.campaign_economy_logged=len(self.turns_seen)
                self.recorder.event('campaign_blocked',turn=len(self.turns_seen),reason='economy_gate',
                    cities=len(s.cities(me)),population=sum(c['size'] for c in s.cities(me)),
                    gold=s.gold(me),disorder=any(c.get('disorder') for c in s.cities(me)))
            return None
        world = terrain.read_map(self.state)
        knowledge = getattr(getattr(self, 'exploration_map', None), 'known', {})
        if world is not None and hasattr(s,'explored'):
            # Resumed games already have explored terrain. A fresh bot process
            # must not wait for a scout to rediscover its recorded routes.
            knowledge={(x,y):'L' if world.is_land(x,y) else 'W'
                       for x in range(terrain.W) for y in range(terrain.H) if s.explored(me,x,y)}
        if world is None or not knowledge:
            return None
        if not hasattr(self, 'campaign'):
            self.campaign = campaign.Campaign()
        import campaign_trace
        campaign_trace.record(self,'refresh',snapshot=s)
        hostile=self.campaign_hostiles(s,me)
        # Memory supplies strength only for enemies on explored squares.
        enemies = [u for u in s.units() if u['civ'] != me and
                   knowledge.get((u['x'], u['y'])) == 'L']
        needs={};protected=set();ours=[u for u in s.units(me) if unit_roster.usable(u)];capital=self.capital_name(s,me)
        for city,near,_ in self.threats(s,me):
            field=campaign.field_threats(near,s.cities(),me)
            need=self.city_need(s,me,city,field)
            retained=[u for u in ours if u['id'] not in self.campaign.members
                      and (u['x'],u['y'])==(city['x'],city['y'])]
            close=[u for u in field if terrain.dist((u['x'],u['y']),(city['x'],city['y']))<=2]
            guard=bot_profiles.aggressive_guard(getattr(self,'bot_profile','standard'),
                city,capital,retained,campaign.strength(close))
            if guard is not None and not (getattr(self,'city_security',None) and self.city_security.recent(city)):
                need=1;protected.add(guard)
            needs[city['id']]=need
        protected.update(getattr(self,'security_protected',set()))
        self.campaign_protected=protected
        turn = len(self.turns_seen)
        move_guard = getattr(self, 'rejected_moves', None)
        rejected_edges = {uid: move_guard.edges(uid, turn)
                          for uid in self.campaign.members} if move_guard else {}
        self.campaign.update(s.cities(), ours, enemies,
            dict(me=me, hostile=hostile,
                 escort_coordination=os.environ.get('CIV_ESCORT_COORDINATION')=='1',
                 attack_on_arrival=os.environ.get('CIV_ATTACK_ON_ARRIVAL')=='1',
                 launch_margin=.8 if bot_profiles.army_profile(getattr(self,'bot_profile','standard')) else 1.5,
                 retreat_margin=.5 if bot_profiles.army_profile(getattr(self,'bot_profile','standard')) else 1.0,
                 mobilize_siege=True,
                 minimum_attackers=4 if getattr(self,'experiment_variant','control')==military_production.VARIANT
                     else 1 if bot_profiles.army_profile(getattr(self,'bot_profile','standard')) else 2,
                 minimum_escorts=2 if getattr(self,'experiment_variant','control')==military_production.VARIANT else 1),
            world, knowledge, needs, turn, rejected_edges=rejected_edges,
            excluded=bot_profiles.campaign_exclusions(getattr(self,'bot_profile','standard'),
                                                       getattr(self,'scout_ids',()),protected))
        policy=getattr(self,'surprise_policy',None)
        if (getattr(self,'bot_profile','standard')==surprise_attack.PROFILE and policy is not None
                and self.campaign.phase in ('assembly','march')
                and policy.commit_campaign(self.campaign.target['owner'],len(self.turns_seen),self.campaign.started)):
            self.campaign.emit('surprise_campaign_committed',len(self.turns_seen),rival=self.campaign.target['owner'],
                authorization_until=policy.authorized[self.campaign.target['owner']])
        self.flush_campaign_events()
        return self.campaign if self.campaign.base else None

    def flush_campaign_events(self):
        for event in self.campaign.events:
            log(f'  Campaign: {event}')
            if getattr(self, 'recorder', None):
                data = dict(event); kind = data.pop('kind')
                self.recorder.event(kind, **data)
        self.campaign.events.clear()

    def deploy_siege(self,s,me,unit):
        """Give new siege a forward destination instead of a permanent home wait."""
        if getattr(self,'state',None) is None or not hasattr(s,'explored'):return None
        world=terrain.read_map(self.state)
        if world is None:return None
        known={(x,y):'L' if world.is_land(x,y) else 'W'
               for x in range(terrain.W) for y in range(terrain.H) if s.explored(me,x,y)}
        land=campaign.KnownLand(world,known);here=(unit['x'],unit['y'])
        blocked=self.route_blocks(s,me)
        guard=getattr(self,'rejected_moves',None)
        edges=guard.edges(unit['id'],len(self.turns_seen)) if guard else ()
        hostile=self.campaign_hostiles(s,me)
        targets=[]
        for city in s.cities():
            target=(city['x'],city['y'])
            if city['owner'] not in hostile or target not in known:continue
            for dx,dy in DIRS:
                goal=((target[0]+dx)%80,target[1]+dy)
                if not 0<=goal[1]<50 or goal in blocked or not land.is_land(*goal):continue
                step=navigation.next_step(land,here,goal,blocked,blocked_edges=edges,max_steps=24)
                if here==goal:return None
                if step is not None:targets.append((terrain.dist(here,goal),goal,step))
        if targets:
            _,goal,step=min(targets)
            reason='enemy_city_rally'
        else:
            planner=getattr(self,'siege_exploration',None)
            if planner is None:self.siege_exploration=planner=exploration.Map()
            planner.known=known
            choice=planner.choose(here,unit['id'],blocked=blocked,edges=edges,turn=len(self.turns_seen))
            if choice is None:return None
            goal=choice['target'];step=choice['direction'];reason='forward_exploration'
        log(f"  Siege deployment: {unit['type']} #{unit['id']} toward {goal} ({reason})")
        if getattr(self,'recorder',None):self.recorder.event('siege_deployment_order',
            turn=len(self.turns_seen),unit_id=unit['id'],unit_type=unit['type'],origin=here,target=goal,reason=reason)
        return step

    def siege_city_attack(self,s,me,unit):
        """Take a favorable adjacent city shot without a campaign assembly wait."""
        self.city_assault=None
        if (unit.get('moves',0)<1 or getattr(self,'state',None) is None
                or not hasattr(s,'explored')):return None
        world=terrain.read_map(self.state)
        if world is None:return None
        hostile=self.campaign_hostiles(s,me)
        here=(unit['x'],unit['y']);choices=[]
        for city in s.cities():
            goal=(city['x'],city['y'])
            if city['owner'] not in hostile or terrain.dist(here,goal)!=1 or not s.explored(me,*goal):continue
            defenders=[u for u in s.units() if (u['x'],u['y'])==goal and u['civ']!=me and u.get('defence',0)>0]
            if not defenders:continue
            screen=campaign.Campaign().enemy_strength(city,defenders,world)
            margin=.8 if bot_profiles.army_profile(getattr(self,'bot_profile','standard')) else 1.2
            if campaign.strength([unit])<margin*screen:continue
            dx=(goal[0]-here[0]+40)%80-40;step=(dx,goal[1]-here[1])
            guard=getattr(self,'rejected_moves',None)
            if guard and guard.blocked(unit['id'],here,step,len(self.turns_seen)):continue
            choices.append((screen,city['id'],goal,step))
        if not choices:return None
        screen,_,goal,step=min(choices)
        self.city_assault=dict(unit_id=unit['id'],target=goal)
        log(f"  City assault: {unit['type']} #{unit['id']} attacks adjacent city at {goal}")
        if getattr(self,'recorder',None):self.recorder.event('opportunistic_assault_selected',
            turn=len(self.turns_seen),unit_id=unit['id'],target=goal,screened_defence=screen)
        return step

    @staticmethod
    def match_roster_city(title,own):
        if not title:return None
        name=re.split(r'\s*\(',title,maxsplit=1)[0].strip().upper()
        resolved=ocr.resolve(name,[c['name'].upper() for c in own])
        if resolved is None or resolved[1]!=0:return None
        matches=[c for c in own if c['name'].upper()==resolved[0]]
        return matches[0] if len(matches)==1 else None

    def wake_campaign_attacker(self, frame):
        """Reactivate one existing attacker from a verified own-city roster."""
        offensive=getattr(self,'campaign',None)
        if offensive is None or offensive.phase!='assembly' or not frame.is_city_screen():return False
        wanted=offensive.activation_ids()
        if not wanted:return False
        s=self.snap(max_age=0);me=self.my_civ(s) if s else None
        if me is None:return False
        title=frame.city_roster_title()
        if not title:return False
        city=self.match_roster_city(title,s.cities(me))
        if city is None:return False
        here=(city['x'],city['y'])
        if terrain.dist(here,campaign.location(offensive.base))>8:return False
        # The first roster row has eight 16-pixel icons in this supported UI.
        # Require the Info tab at its known location, not another city sub-page.
        self.state.confirm_city_units(*here)
        s=self.snap(max_age=0)
        if s is None:return False
        roster=sorted((u for u in s.units(me) if (u['x'],u['y'])==here),key=lambda u:u['id'])
        attempts=getattr(self,'campaign_activations',set())
        failed=getattr(self,'campaign_activation_failures',set())
        for index,unit in enumerate(roster[:8]):
            identity=(offensive.started,city['id'],unit['id'],unit['type'])
            key=identity+(len(self.turns_seen),)
            record=offensive.members.get(unit['id'])
            if (unit['id'] not in wanted or record is None or unit['type']!=record['type']
                    or key in attempts or identity in failed or unit.get('busy')
                    or not (unit.get('fortified') or unit.get('sentry'))):continue
            attempts.add(key);self.campaign_activations=attempts
            winio.click(self.hwnd,108+16*index,124)
            verified=False
            for _ in range(8):
                time.sleep(.15);after=self.snap(max_age=0)
                found=next((u for u in after.units(me) if u['id']==unit['id'] and u['type']==unit['type']),None) if after else None
                if found and not found.get('fortified') and not found.get('sentry'):
                    verified=True;break
            log(f"  Campaign: activate {unit['type']} #{unit['id']} in {city['name']} - verified={verified}")
            if getattr(self,'recorder',None):self.recorder.event('campaign_unit_activated',
                turn=len(self.turns_seen),unit_id=unit['id'],unit_type=unit['type'],city=city['name'],verified=verified)
            if verified:
                getattr(self,'campaign_roster_failures',{}).pop(city['id'],None)
            else:
                failed.add(identity);self.campaign_activation_failures=failed
                self.snapshot('campaign_activation_unverified')
            return True
        return False

    def open_campaign_roster(self,frame):
        offensive=getattr(self,'campaign',None)
        if offensive is None or offensive.phase!='assembly':return False
        wanted=offensive.activation_ids()
        if not wanted:return False
        s=self.snap(max_age=0);me=self.my_civ(s) if s else None
        if me is None:return False
        tried=getattr(self,'campaign_roster_visits',set())
        activations=getattr(self,'campaign_activations',set())
        failed=getattr(self,'campaign_activation_failures',set())
        failures=getattr(self,'campaign_roster_failures',{})
        cities=sorted(s.cities(me),key=lambda c:terrain.dist((c['x'],c['y']),campaign.location(offensive.base)))
        for city in cities:
            here=(city['x'],city['y']);key=(offensive.started,city['id'],len(self.turns_seen))
            if key in tried or terrain.dist(here,campaign.location(offensive.base))>8:continue
            eligible=[u for u in s.units(me) if (u['x'],u['y'])==here and u['id'] in wanted
                      and not u.get('busy') and (u.get('fortified') or u.get('sentry'))
                      and (offensive.started,city['id'],u['id'],u['type'],len(self.turns_seen)) not in activations
                      and (offensive.started,city['id'],u['id'],u['type']) not in failed]
            if not eligible:continue
            schedule=getattr(self,'campaign_roster_schedule',None)
            if schedule is None:self.campaign_roster_schedule=schedule=unit_roster.RefreshSchedule()
            # Failed visits must not permanently strand a reserved member.
            # Keep bounded backoff; changed membership starts a fresh attempt.
            if not schedule.request(city,eligible,len(self.turns_seen)):continue
            tried.add(key);self.campaign_roster_visits=tried
            failures[city['id']]=failures.get(city['id'],0)+1;self.campaign_roster_failures=failures
            log(f"  Campaign: inspecting parked attackers in {city['name']}")
            opened=self.open_city(frame,city['name'],verify_position=True)
            if getattr(self,'recorder',None):self.recorder.event('campaign_roster_visit',
                turn=len(self.turns_seen),city=city['name'],unit_ids=[u['id'] for u in eligible],verified=opened)
            if opened:
                self.want_change=False  # activation visit preserves current production
                return True
        return False

    def counterattack_step(self, s, me, unit):
        world = terrain.read_map(self.state) if self.state is not None else None
        if world is None:
            return None
        hostile = {c for c in range(8) if c != me and (c == 0 or not s.diplomacy(me, c)['peace'])}
        enemies = [u for u in s.units() if u['civ'] in hostile]
        here = (unit['x'], unit['y'])
        blocked = self.route_blocks(s, me)
        guard = getattr(self, 'rejected_moves', None)
        edges = guard.edges(unit['id'], len(self.turns_seen)) if guard else ()
        for goal in counterattack.targets(unit, s.cities(me), enemies, s.cities(), world):
            step = navigation.next_step(world, here, goal, blocked - {goal}, blocked_edges=edges, max_steps=3)
            if step is not None:
                log(f"  {unit['type']} #{unit['id']}: local counterattack toward {goal}")
                if getattr(self, 'recorder', None):
                    self.recorder.event('counterattack_order', unit_id=unit['id'],
                        origin=here, target=goal, direction=step, turn=len(self.turns_seen))
                return step
        return None

    def barbarian_diplomat_step(self, s, me, unit):
        """Chase nearby, unescorted barbarian leaders over safe land routes."""
        if unit.get("attack", 0) <= 0:
            return None
        here = (unit["x"], unit["y"])
        enemies = [u for u in s.units() if u["civ"] != me]
        targets = [u for u in enemies if u["civ"] == 0 and u["type"] == "Diplomat"
                   and 0 < self.map_dist(here, (u["x"], u["y"])) <= 6
                   and not any(e.get("defence", 0) > 0 and
                               (e["x"], e["y"]) == (u["x"], u["y"])
                               for e in enemies)]
        if not targets:
            return None
        world = terrain.read_map(self.state) if self.state is not None else None
        if world is None:
            return None
        blocked = self.route_blocks(s, me)
        foreign_cities = {(c["x"], c["y"]) for c in s.cities() if c["owner"] != me}
        for target in sorted(targets, key=lambda u: self.map_dist(here, (u["x"], u["y"]))):
            goal = (target["x"], target["y"])
            if goal in foreign_cities:
                continue
            step = navigation.next_step(world, here, goal, blocked - {goal})
            if step is not None:
                log(f"  {unit['type']} #{unit['id']} pursues barbarian Diplomat at {goal}")
                return step
        return None

    def maybe_manage_city(self, info, pos):
        """A unit is standing in a city: if that city's build order hasn't
        been reviewed recently, open it and pick new production.

        Disabled: production is now reviewed from game memory (finished or
        stale builds, see defend_cities); this path opened the wrong city
        when the unit's home differed from the city it stood in."""
        return False
        home = info.lines[3] if len(info.lines) > 3 else ""
        if not home or home == "NONE" or "?" in home or "(" in home:
            return False
        turn = len(self.turns_seen)
        last = self.managed.get(home)
        built = self.planner.chosen.get(home, [None])[-1]
        # Re-plan only when the thing we ordered has just been produced
        # (switching mid-build wastes shields), or as a rare safety check.
        if last is not None:
            just_built = info.type == built and turn - last >= 2
            if not just_built and turn - last < 20:
                return False
        self.managed[home] = turn
        self.want_change = True
        log(f"  reviewing production in {home}")
        before = self.grab()
        winio.click(self.hwnd, MAP_X + TILE * pos[0] + 8, MAP_Y + TILE * pos[1] + 8)
        self.wait_change(before, 1.5)
        return True

    def flush_village_events(self):
        tracker=getattr(self,'village_tracker',None)
        if tracker is None:return
        for event in tracker.events:
            data=dict(event);kind=data.pop('kind')
            if getattr(self,'recorder',None):self.recorder.event(kind,**data)
            if kind in ('tribal_hut_visit','tribal_hut_outcome','tribal_hut_notice'):
                log(f'  Tribal village: {kind} {data}')
        tracker.events.clear()

    def observe_tribal_villages(self,frame=None,snapshot=None,me=None,settled=None):
        tracker=getattr(self,'village_tracker',None)
        if tracker is None:return
        s=snapshot if snapshot is not None else self.snap(max_age=0)
        me=self.my_civ(s) if me is None and s is not None else me
        clock=getattr(self,'game_clock',None)
        if s is None or me is None or clock is None or clock.origin is None:return
        native=getattr(s,'native_turn',None)
        if type(native) is not int or native<clock.origin:return
        elapsed=native-clock.origin
        if settled is None:settled=bool(frame and frame.is_map_view() and not frame.has_popup())
        tracker.observe(s,me,elapsed,settled=settled)
        if frame is not None and not settled and tracker.pending:
            text=' '.join(text for _,_,text in menus.rows(frame))
            tracker.notice(text,elapsed)
        self.flush_village_events()

    def explore_keys(self, pos, frame, cities=()):
        """Prioritize unknown terrain using the accumulated observed map."""
        if pos is None:
            return ['space']  # do not explore blindly without locating the unit
        grid = frame.terrain_grid()
        pc, pr = pos

        # Retain only actually observed terrain across viewport scrolling.
        # A viewport boundary is not itself evidence of undiscovered terrain.
        here=getattr(self,'last_map_pos',None)
        if here is not None:
            if not hasattr(self,'exploration_map'):
                self.exploration_map=exploration.Map()
            offset=(here[0]-pc,here[1]-pr)
            self.exploration_map.observe(grid,offset)
            s=self.snap(max_age=0)
            me=self.my_civ(s) if s else None
            if me is not None:self.review_exploration(s,me)
            blocked=self.route_blocks(s,me) if s is not None and me is not None else set()
            uid=getattr(self,'moving_unit_id',None)
            guard=getattr(self,'rejected_moves',None)
            edges=guard.edges(uid,len(self.turns_seen)) if guard else ()
            villages={((c+offset[0])%terrain.W,r+offset[1]) for c,r in
                      huts.find(frame.px,MAP_X,MAP_Y,TILE,COLS,ROWS)}
            import hut_screen_audit
            hut_screen_audit.record(self,frame,here,offset,villages)
            tracker=None
            if s is not None and me is not None and all(callable(getattr(s,k,None)) for k in ('units','cities','gold','techs')):
                if not hasattr(self,'village_tracker'):self.village_tracker=huts.Tracker()
                tracker=self.village_tracker
                self.observe_tribal_villages(snapshot=s,me=me,settled=False)
                elapsed=max(0,len(self.turns_seen)-1)
                clock=getattr(self,'game_clock',None)
                if clock is not None and clock.origin is not None and type(getattr(s,'native_turn',None)) is int:
                    elapsed=s.native_turn-clock.origin
                new_villages=villages-set(tracker.known)-tracker.visited
                tracker.sightings(villages,elapsed)
                if new_villages and getattr(self,'recorder',None) and getattr(self,'village_views_saved',0)<8:
                    self.village_views_saved=getattr(self,'village_views_saved',0)+1
                    shot=self.recorder.directory/f'hut-sighting-{self.village_views_saved:02d}.png'
                    frame.img.save(shot)
                    self.recorder.event('tribal_hut_view',turn=elapsed+1,elapsed_turns=elapsed,
                        locations=sorted(new_villages),origin=here,offset=offset,screenshot=str(shot))
                self.flush_village_events()
            aggressive=(getattr(self,'experiment_variant','control')==huts.AGGRESSIVE_VARIANT
                        and tracker is not None and huts.military_explorer(
                            next((u for u in s.units(me) if u['id']==uid),None),s.units(me),s.cities(me)))
            prefer=aggressive or (getattr(self,'experiment_variant','control')==huts.PRIORITY_VARIANT
                    and uid in self.scout_ids and tracker is not None
                    and any(u['id']==uid and u['type'] in exploration_director.SCOUTS for u in s.units(me)))
            director=getattr(self,'exploration_director',None)
            world=getattr(director,'world',None)
            team={u['id']:(u['x'],u['y']) for u in s.units(me)
                  if u['id'] in self.scout_ids and not any(u.get(k) for k in ('busy','fortified','sentry'))} if s is not None and me is not None else {}
            def travel_cost(a,b):
                return 1 if world is not None and world.has(*a,terrain.ROAD|terrain.CITY) and world.has(*b,terrain.ROAD|terrain.CITY) else 3
            choice=self.exploration_map.choose(here,uid,blocked,edges,set(tracker.known) if prefer else villages,
                turn=len(self.turns_seen),cost=travel_cost,team=team,prefer_villages=prefer,
                village_cost_limit=None if aggressive else 18)
            if choice:
                if tracker is not None:
                    destination=((here[0]+choice['direction'][0])%terrain.W,here[1]+choice['direction'][1])
                    tracker.order(uid,here,destination,villages,s,me,elapsed)
                    self.flush_village_events()
                self.heading=choice['direction']
                log(f"  explorer #{uid}: {choice['reason']} toward {choice['target']}")
                if getattr(self,'recorder',None):
                    self.recorder.event('exploration_order',unit_id=uid,origin=here,turn=len(self.turns_seen),
                        direction=choice['direction'],policy=exploration.VERSION,
                        **self.exploration_map.last_choice.get(uid,{'target':choice['target']}))
                return [DIRS[choice['direction']],'space']
            self.heading=None
            return ['space']  # no reachable frontier; reconsider next turn

        turn = len(self.turns_seen)
        blocked = set()
        if self.last_map_pos is not None:
            ox = self.last_map_pos[0] - pc
            oy = self.last_map_pos[1] - pr
            blocked = {(c, r) for r in range(ROWS) for c in range(COLS)
                       if turn - self.blocked.get(((c + ox) % terrain.W, r + oy), -99) < 20}

        villages = huts.find(frame.px, MAP_X, MAP_Y, TILE, COLS, ROWS)
        if villages:
            log(f"  villages in sight at screen squares {sorted(villages)}")

        def land(c, r):
            return (0 <= c < COLS and 0 <= r < ROWS and
                    (grid[r][c] == "L" or (c, r) in villages)
                    and (c, r) not in blocked)

        def frontier(c, r):
            return any(0 <= c + dx < COLS and 0 <= r + dy < ROWS and
                       grid[r + dy][c + dx] == "." for dx, dy in DIRS)

        # Breadth-first search from the unit, remembering each square's
        # first step so we know which way to go.
        first = {}
        queue = []
        for d in self.ordered_dirs():
            n = (pc + d[0], pr + d[1])
            if land(*n) and n not in cities and n not in first:
                first[n] = d
                queue.append(n)
        goal = None
        edge = None
        while queue:
            cur = queue.pop(0)
            if cur in villages and goal is None:
                goal = cur
            if edge is None and frontier(*cur):
                edge = cur
                break
            for d in DIRS:
                n = (cur[0] + d[0], cur[1] + d[1])
                if land(*n) and n not in first and n != pos:
                    first[n] = first[cur]
                    queue.append(n)
        goal = edge or goal
        land_dirs = [d for d in self.ordered_dirs()
                     if land(pc + d[0], pr + d[1])]
        if goal is None:
            # No evidenced frontier in this view: wait for new information.
            self.heading = None
            return ['space']
        step = first[goal]
        self.heading = step
        rest = [d for d in land_dirs if d != step]
        return [DIRS[step]] + [DIRS[d] for d in rest]

    def ordered_dirs(self):
        """All 8 directions, current heading first (keeps scouts moving on)."""
        dirs = list(DIRS)
        random.shuffle(dirs)
        if self.heading in dirs:
            dirs.remove(self.heading)
            dirs.insert(0, self.heading)
        return dirs

    def settler_plan(self, info, pos, cities, frame):
        """Settlers either improve land (see worker_plan) or expand: found a
        city only at a verified, adequately spaced site."""
        if pos is None:
            # A missing blinking marker must not bypass site selection.
            return self.site_plan(info, pos, cities, frame) or ['space']
        road = self.city_road_plan(info, pos, cities, frame)
        if road:
            return road
        worker = self.worker_plan(info, pos, cities, frame)
        if worker:
            return worker                   # this Settlers is a land worker
        site = self.site_plan(info, pos, cities, frame)
        if site is not None:
            return site
        if self.state is not None and self.snap() is not None:
            # Memory works but there's no valid site left nearby: never
            # squeeze a city in - improve land instead.
            return self.worker_plan(info, pos, cities, frame, force=True) or                 self.away_keys(pos, cities, frame)
        # A cropped screen cannot prove distance from off-screen cities.
        # Without world-state verification, explore rather than found blindly.
        return self.away_keys(pos, cities, frame)

    def city_road_plan(self, info, pos, cities, frame):
        """One spare Settler links nearby cities before ordinary improvements."""
        if getattr(self, 'city_roads_policy', 'early') != 'early' or pos is None:
            return None
        s = self.snap(max_age=0); me = self.my_civ(s) if s else None
        if s is None or me is None or getattr(self,'state',None) is None:
            return None
        our = s.cities(me)
        if not 2 <= len(our) <= 5:
            return None
        unit = self.active_map_pos(s, me, 'Settlers', pos, cities)
        if unit is None:
            return None
        uid=unit['id'];units=s.units(me)
        settlers={u['id'] for u in units if u['type']=='Settlers'}
        jobs={u:j for u,j in getattr(self,'road_jobs',{}).items() if u in settlers}
        self.road_jobs=jobs
        if uid in getattr(self,'site_targets',{}):
            jobs.pop(uid,None)
            return None
        # Retain one founding Settler until the fourth city, and never recruit
        # a settler already walking to an assigned city site.
        founders=settlers-set(getattr(self,'worker_ids',set()))-set(jobs)
        assigned=settlers.intersection(getattr(self,'site_targets',{}))
        if len(our)<expansion_policy.EARLY_CITIES and getattr(self,'free_sites',0)>0 and not assigned and founders and uid==min(founders):
            return None
        if jobs and uid not in jobs:
            return None
        world=terrain.read_map(self.state)
        if world is None:
            return None
        previous=jobs.get(uid)
        if previous and world.has(*previous[0],terrain.ROAD):
            if getattr(self,'recorder',None):
                self.recorder.event('city_road_completed',turn=len(self.turns_seen),unit=uid,square=previous[0])
            jobs.pop(uid,None)
        danger=city_roads.danger_blocks(s.cities(),s.units(),me)
        here=(unit['x'],unit['y'])
        if here in danger:
            jobs.pop(uid,None)
            return None
        blocked=self.route_blocks(s,me)|danger
        taken={sq for u,(sq,_) in getattr(self,'worker_jobs',{}).items() if u!=uid}
        choice=city_roads.plan(world,here,our,blocked,taken,getattr(self,'bad_jobs',set()))
        if choice is None:
            jobs.pop(uid,None)
            return None
        sq=choice['square'];key=(sq,tuple(choice['cities']))
        if jobs.get(uid)!=key:
            log(f"  Settlers #{uid}: city link {choice['cities']} - road at {sq} ({choice['missing_tiles']} tiles missing)")
            if getattr(self,'recorder',None):
                self.recorder.event('city_road_assignment',turn=len(self.turns_seen),unit=uid,**choice)
        jobs[uid]=key
        if here==sq:
            self.pending_job=(uid,sq,'road')
            return ['r','space']
        return self.march_keys(here,sq,pos,cities,frame,extra_blocked=danger)

    # -- Settlers as workers (roads, irrigation, mines)
    JOB_KEYS = {"road": "r", "irrigate": "i", "mine": "m"}

    def record_memory_identity(self,me,unit,unit_type,method,anchors=0):
        if not getattr(self,'recorder',None):return
        turn=len(getattr(self,'turns_seen',()))
        seen_turn,seen=getattr(self,'memory_identity_seen',(None,set()))
        if seen_turn!=turn:seen=set()
        if unit['id'] not in seen:
            self.recorder.event('unit_identity_resolved',turn=turn,civ=me,unit_id=unit['id'],
                unit_type=unit_type,x=unit['x'],y=unit['y'],method=method,
                selection_layout=gamestate.SELECTION_LAYOUT_VERSION,matched_anchors=anchors)
            seen.add(unit['id'])
        self.memory_identity_seen=(turn,seen)

    def active_map_pos(self, s, me, unit_type, pos, screen_cities):
        """Map (x, y) of the blinking unit: match memory's candidate units
        against the cities visible on screen (screen square + offset must
        land on a real city)."""
        self.active_stack_candidates={}
        self.unresolved_stack=[]
        roster=getattr(self,'unit_registry',None)
        if roster is None:self.unit_registry=roster=unit_registry.UnitRegistry()
        roster.refresh(dict(u,civ=me) for u in s.units(me))
        panel=getattr(self,'identity_panel',None)
        if panel is not None and panel.type!=unit_type:panel=None
        cands=roster.candidates(me,unit_type,panel,s.cities())
        self.identity_matching=dict(reason='no_candidates' if not cands else 'no_anchor_match',
                                    candidates=roster.candidate_audit,scores=[],screen_cities=sorted(screen_cities))
        trace=self.identity_matching
        image=getattr(self,'identity_map_image',None)
        offset=roster.aligned_offset(image)
        viewport_matched=False
        if offset is not None:
            located=[u for u in cands if ((u['x']-pos[0])%80,u['y']-pos[1])==offset]
            # Fresh visible anchors must agree with the remembered offset.
            known={(c['x'],c['y']) for c in s.cities()}
            if located and all(((x+offset[0])%80,y+offset[1]) in known for x,y in screen_cities):
                cands=located
                viewport_matched=True
        visually_unique=len(cands)==1
        candidate_locations={(u['x'],u['y']) for u in cands}
        selected_id=s.selected_unit_id(me) if hasattr(s,'selected_unit_id') else None
        if selected_id is not None:
            trace['memory_selected_unit_id']=selected_id
            if panel is not None and hasattr(s,'civ_id') and s.civ_id(panel.civ)!=me:
                trace['reason']='memory_selection_civ_conflict'
                return None
            cands=[u for u in cands if u['id']==selected_id]
            if not cands:
                trace['reason']='memory_selection_roster_conflict'
                return None
        alignment=getattr(self,'identity_terrain_alignment',None)
        if (alignment and selected_id==alignment['unit_id'] and len(cands)==1
                and ((cands[0]['x']-pos[0])%80,cands[0]['y']-pos[1])==alignment['offset']):
            trace['reason']='memory_selection_terrain_alignment'
            trace['terrain_alignment']=alignment
            roster.remember(alignment['offset'],image)
            self.record_memory_identity(me,cands[0],unit_type,trace['reason'])
            return cands[0]
        if len(cands) == 1 and not screen_cities:
            verified=getattr(self,'identity_verified_selection',None)
            if (selected_id is not None and panel is not None and verified is not None
                    and verified==(unit_selection.memory_signature(s,me),unit_selection.panel_signature(panel),pos)):
                trace['reason']='memory_selection_verified_blink'
                trace['selected_unit_id']=selected_id
                roster.remember(((cands[0]['x']-pos[0])%80,cands[0]['y']-pos[1]),image)
                self.record_memory_identity(me,cands[0],unit_type,trace['reason'])
                return cands[0]
            if not visually_unique and not viewport_matched and len(candidate_locations)!=1:
                trace['reason']='memory_selection_needs_map_anchor'
                return None
            trace['reason']=('memory_selection_unique' if visually_unique else 'memory_selection_stack') if selected_id is not None else 'unique_candidate'
            trace['selected_unit_id']=cands[0]['id']
            if selected_id is not None:self.record_memory_identity(me,cands[0],unit_type,trace['reason'])
            return cands[0]
        known = {(ct["x"], ct["y"]) for ct in s.cities()}
        best, best_hits, ties = None, -1, 0
        matched=[]
        for u in cands:
            ox, oy = u["x"] - pos[0], u["y"] - pos[1]
            hits = sum(((cx + ox) % 80, cy + oy) in known for cx, cy in screen_cities)
            trace['scores'].append(dict(id=u['id'],offset=[ox%80,oy],anchor_hits=hits))
            if hits > best_hits:
                best, best_hits, ties = u, hits, 1
                matched=[u]
            elif hits == best_hits:
                ties += 1
                matched.append(u)
        offensive=getattr(self,'campaign',None)
        if (best_hits>0 or viewport_matched) and ties>1 and len({(u['x'],u['y']) for u in matched})==1:
            self.unresolved_stack=matched
            trace['reason']='stack_ambiguous'
        elif best_hits>0 and ties>1:
            trace['reason']='anchor_ambiguous'
        if (best_hits>0 and ties>1 and unit_type in ATTACKERS and offensive is not None
                and all(offensive.members.get(u['id'],{}).get('role')=='attacker' for u in matched)
                and len({(u['x'],u['y'],u.get('attack'),u.get('veteran',False),u['moves']) for u in matched})==1):
            # Same-role, equally strong attackers receive the same move. Their
            # exact ID is resolved from the resulting memory change, not guessed.
            self.active_stack_candidates={u['id']:(u['x'],u['y'],u['moves'],me,u['type']) for u in matched}
            trace['reason']='equivalent_campaign_stack'
            return min(matched,key=lambda u:u['id'])
        if best_hits>0 and ties==1:
            trace['reason']='memory_selection_anchor_match' if selected_id is not None else 'anchor_match'
            trace['selected_unit_id']=best['id']
            roster.remember(((best['x']-pos[0])%80,best['y']-pos[1]),image)
            if selected_id is not None:self.record_memory_identity(me,best,unit_type,trace['reason'],best_hits)
            return best
        return None

    def settler_blocked(self):
        """Replan a worker assignment after recording a treaty obstacle."""
        s = self.snap(max_age=0)
        me = self.my_civ(s) if s else None
        if s is None or me is None or self.last_pos is None:
            return
        frame = self.grab()
        unit = self.active_map_pos(s, me, "Settlers", self.last_pos,
                                   self.locate_active()[2])
        if unit is None:
            return
        uid = unit["id"]
        # A blocked route does not make the destination a bad city site.
        self.worker_jobs.pop(uid, None)
        log(f"  Settlers #{uid}: treaty obstacle recorded - replanning route")

    def capital_settler(self, snapshot, me):
        settlers = [u for u in snapshot.units(me) if u['type'] == 'Settlers'
                    and u['moves'] > 0 and not any(u.get(flag) for flag in ('busy', 'fortified', 'sentry'))]
        uid = getattr(self, 'moving_unit_id', None)
        return next((u for u in settlers if u['id'] == uid), settlers[0] if len(settlers) == 1 else None)

    def check_capital_build(self, frame):
        me, site = self.capital_build_pending
        snapshot = self.snap(max_age=0)
        if snapshot is None or self.my_civ(snapshot) != me:
            self.snapshot('capital_build_unverified', frame=frame)
            raise BotStop('capital_build_unverified')
        self.capital_build_pending = None
        confirmed = any((c['x'], c['y']) == site for c in snapshot.cities(me))
        if not confirmed:
            self.capital_rejected_sites = getattr(self, 'capital_rejected_sites', set()) | {site}
        if getattr(self, 'recorder', None):
            self.recorder.event('capital_build_result', site=site, confirmed=confirmed,
                                turn=len(self.turns_seen))

    def site_plan(self, info, pos, cities, frame):
        """Walk to the best legal city site (see sites.py) and found it."""
        s = self.snap(max_age=0)
        me = self.my_civ(s) if s else None
        if s is None or me is None:
            return None
        ours = s.cities(me)
        if not ours:
            unit = self.capital_settler(s, me)
            world = terrain.read_map(self.state) if self.state is not None else None
            if unit is None or world is None:
                return None
            turn = len(self.turns_seen)
            if not hasattr(self, 'capital_search_started'):
                self.capital_search_started = turn
            rejected = getattr(self, 'capital_rejected_sites', set())
            here = (unit['x'], unit['y'])
            everyone = s.cities()
            if turn - self.capital_search_started < 12:
                if here not in rejected and sites.valid(world, here, everyone, ours):
                    return ['b']
                target = sites.best_site(world, here, everyone, ours,
                                         blocked=self.route_blocks(s, me), excluded=rejected)
                if target is not None:
                    return self.march_keys(here, target, pos, cities, frame)
            self.snapshot('capital_founding_stalled', frame=frame)
            raise BotStop('capital_founding_stalled')
        if pos is None:
            return None
        unit = self.active_map_pos(s, me, "Settlers", pos, cities)
        world = terrain.read_map(self.state)
        if unit is None or world is None:
            return None
        uid, here = unit["id"], (unit["x"], unit["y"])
        everyone = s.cities()
        target = self.site_targets.get(uid)
        blocked = self.route_blocks(s, me)
        reachable = terrain.reachable(world, here, sites.SEARCH, blocked)
        if target is None or target not in reachable or not sites.valid(world, target, everyone, ours):
            taken = [t for u, t in self.site_targets.items() if u != uid] + list(self.bad_sites)
            target = sites.best_site(world, here, everyone, ours, taken, blocked)
            if target is None:
                self.site_targets.pop(uid, None)
                return None
            self.site_targets[uid] = target
            near = min(terrain.dist(target, (c["x"], c["y"])) for c in everyone)
            log(f"  Settlers #{uid}: new city site {target} "
                f"({terrain.NAMES.get(world.terrain(*target), '?')}, "
                f"{near} squares from the nearest city)")
        if here == target:
            self.site_targets.pop(uid, None)
            log(f"  Settlers #{uid}: founding a city at {target}")
            return ["b"]
        return self.march_keys(here, target, pos, cities, frame)

    def worker_plan(self, info, pos, cities, frame, force=False):
        """Once the empire has a few cities, some Settlers improve land:
        go to the most valuable job near our cities and do it."""
        s = self.snap(max_age=0)
        me = self.my_civ(s) if s else None
        if s is None or me is None or pos is None:
            return None
        our = s.cities(me)
        if not our:
            return None
        unit = self.active_map_pos(s, me, "Settlers", pos, cities)
        if unit is None:
            return None
        uid = unit["id"]
        n = len(our)
        if uid not in self.worker_ids:
            # Expansion first; then one worker per 3 cities; all once big.
            wanted = 0 if n < 4 else (n // 3 if n < 12 else 99)
            if len(self.worker_ids) >= wanted and not force:
                return None
            self.worker_ids.add(uid)
            log(f"  Settlers #{uid} becomes a worker (roads, irrigation, mines)")
        world = terrain.read_map(self.state)
        if world is None:
            return None
        despot = s.government(me) in ("Despotism", "Anarchy")
        here = (unit["x"], unit["y"])
        taken = {sq for u, (sq, _) in self.worker_jobs.items() if u != uid}
        job = self.worker_jobs.get(uid)
        blocked = self.route_blocks(s, me)
        reachable = terrain.reachable(world, here, 15, blocked)
        if job is None or job[0] not in reachable or (job[0], job[1]) in self.bad_jobs or \
                job[1] not in workers.possible_jobs(world, *job[0]):
            best = workers.plan(world, here, our, despot, taken, self.bad_jobs, blocked)
            if best is None:
                return None
            job = (best[1], best[2])
            self.worker_jobs[uid] = job
            log(f"  worker #{uid}: {job[1]} at {job[0]} "
                f"({terrain.NAMES.get(world.terrain(*job[0]), '?')})")
        sq, what = job
        if here == sq:
            self.pending_job = (uid, sq, what)
            return [self.JOB_KEYS[what], "space"]
        return self.march_keys(here, sq, pos, cities, frame)

    def toward_keys(self, pos, cities):
        """Step toward the nearest city (best directions first)."""
        pc, pr = pos
        tc, tr = min(cities, key=lambda t: max(abs(t[0] - pc), abs(t[1] - pr)))
        order = sorted(DIRS, key=lambda d: max(abs(tc - pc - d[0]), abs(tr - pr - d[1]))
                       + 0.1 * (abs(tc - pc - d[0]) + abs(tr - pr - d[1])))
        return [DIRS[d] for d in order[:3]]

    def away_keys(self, pos, cities, frame):
        """Move away from known cities over land (never into water)."""
        pc, pr = pos
        grid = frame.terrain_grid()
        scores = {}
        for (dx, dy) in DIRS:
            c, r = pc + dx, pr + dy
            if not (0 <= c < COLS and 0 <= r < ROWS) or grid[r][c] != "L":
                continue
            near = min((max(abs(c - a), abs(r - b)) for a, b in cities), default=5)
            scores[(dx, dy)] = near + random.random() * 1.5
        order = sorted(scores, key=lambda d: -scores[d])
        if not order:
            return self.explore_keys(pos, frame, cities)
        return [DIRS[d] for d in order]


def main():
    global LOG_DIR
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--turns", type=int, help="stop after this many turns")
    ap.add_argument("-v", "--verbose", action="store_true",
                    help="log every action and save popup screenshots")
    ap.add_argument("--brain", metavar="MODEL",
                    help="let a local Ollama model (e.g. gemma3:12b) make "
                         "production and research decisions")
    ap.add_argument("--new-game", choices=LEVELS, metavar="LEVEL",
                    help="start a fresh game at this difficulty "
                         "(chieftain, warlord, prince, king, emperor)")
    ap.add_argument("--brain-scope", choices=("production", "all"), default="production",
                    help="use model for production only (default), or also strategy/research; no training")
    ap.add_argument("--runs-dir", default=os.path.join(ocr.DATA_DIR, "experiments"),
                    help="directory for experiment recordings")
    ap.add_argument("--no-record", action="store_true", help="disable experiment recording")
    ap.add_argument('--defense-model',type=Path,help='frozen learned city-defense model; shadow scores only, no action changes')
    ap.add_argument("--label", default="", help="human-readable experiment label")
    ap.add_argument('--bot-profile', choices=tuple(bot_profiles.ACTIVE_NAMES), default=bot_profiles.DEFAULT_PROFILE)
    ap.add_argument('--civilization', default='Romans', help='Civilization label in the fresh-game tribe menu')
    ap.add_argument('--exploration-policy', choices=('control',huts.AGGRESSIVE_VARIANT), default='control')
    ap.add_argument("--split", choices=("train", "eval"), default="train",
                    help="evaluation runs are never included in training exports")
    ap.add_argument("--start-id", default="unspecified",
                    help="user-declared starting position label; not proof of a loaded save")
    ap.add_argument("--difficulty", choices=LEVELS, help="declared difficulty of a resumed game")
    ap.add_argument("--seed", type=int, help="seed bot tie-breaking only, not Civ world generation")
    ap.add_argument("--no-wait", action="store_true", help="close packaged bot without an exit prompt")
    ap.add_argument('--audit-screens', type=Path, help='offline labelled screenshot manifest; no game/input')
    ap.add_argument('--comparison-context',type=Path,help='frozen saved-start comparison job; isolates slot zero')
    ap.add_argument('--audit-output', type=Path, help='offline recognition audit JSON destination')
    ap.add_argument("--dosbox-pid", type=int, help="control only this batch-owned DOSBox process")
    ap.add_argument("--status-file", help="batch runner heartbeat path")
    ap.add_argument("--stop-file", help="stop cleanly when this file exists")
    ap.add_argument("--brain-cpu", action="store_true", help="run Ollama on CPU to avoid CUDA failures")
    ap.add_argument("--brain-timeout", type=float, default=20,
                    help="seconds to wait for a model choice before using rules (default 20)")
    ap.add_argument('--production-memory', type=Path,
                    help='optional frozen training-split production experience artifact; requires --brain')
    ap.add_argument('--city-roads',choices=('off','early'),default='early',help='early safe road links between nearby cities')
    args = ap.parse_args()
    comparison=None
    if args.comparison_context:
        import paired_comparison
        if args.new_game:ap.error('Saved comparisons cannot request a new game')
        comparison=paired_comparison.read(args.comparison_context)
        paired_comparison.validate_context(comparison,sys.executable if getattr(sys,'frozen',False) else __file__)
        if args.no_record:ap.error('Comparisons require recording')
        args.split='eval'
        args.seed=comparison['bot_seed']
        args.bot_profile=comparison.get('profile',args.bot_profile)
        if args.bot_profile not in bot_profiles.ACTIVE_NAMES:
            ap.error('Historical profiles require their archived source; the active bot is standard')
        args.city_roads=comparison.get('city_roads','off')
        args.start_id=comparison['experiment_id']+'/'+comparison['start_id']
    if args.audit_screens:
        import json
        from PIL import Image
        from screen_replay import recognize
        cases = []
        for row in json.loads(args.audit_screens.read_text(encoding='utf-8')):
            with Image.open(row['path']) as picture:
                actual = ('invalid_capture' if picture.width * 200 != picture.height * 320 else
                          recognize(Frame(picture.convert('RGB').resize((320, 200), 0))))
            cases.append({**row, 'actual': actual, 'passed': actual == row['expected']})
        report = {'passed': all(r['passed'] for r in cases), 'cases': cases,
                  'glyph_count': len(ocr._glyphs), 'glyph_file': ocr.GLYPH_FILE}
        if args.audit_output:
            args.audit_output.write_text(json.dumps(report, indent=2), encoding='utf-8')
        print(f"Offline screen audit: {sum(r['passed'] for r in cases)}/{len(cases)} passed; glyphs={len(ocr._glyphs)}", flush=True)
        if not report['passed']:
            raise SystemExit(1)
        return
    if args.turns is not None and args.turns < 1:
        ap.error("--turns must be positive")
    if args.brain_timeout <= 0:
        ap.error("--brain-timeout must be positive")
    if args.production_memory and not args.brain:
        ap.error('--production-memory requires --brain')
    memory = production_memory.ProductionMemory(args.production_memory) if args.production_memory else None
    if args.defense_model and args.no_record:ap.error('--defense-model requires experiment recording')
    defense_advisor=learned_defense.Advisor(args.defense_model) if args.defense_model else None
    if comparison and comparison.get('rule')==defense_trial.VARIANT:
        if defense_advisor is None or defense_advisor.digest!=comparison.get('defense_model_sha256'):
            ap.error('Learned-defense comparison requires its frozen model')
    defense_identity=defense_advisor.identity() if defense_advisor else {}
    if comparison and comparison.get('variant')==defense_trial.VARIANT:
        defense_identity.update(mode='reinforcement_priority_trial',changes_game_actions=True)
    if args.seed is not None:
        random.seed(args.seed)
    recorder = None
    if not args.no_record:
        recorder = experiments.EpisodeRecorder(args.runs_dir, {
            "label": args.label, "split": args.split, "model": args.brain,
            "city_roads":args.city_roads, "bot_profile": args.bot_profile, "bot_name": bot_profiles.NAMES[args.bot_profile],
            "expansion_policy": expansion_policy.VERSION,
            "unit_recovery_policy": "bounded_park_v1",
            "campaign_policy": campaign.VERSION,
            "research_budget_policy":research_budget.VERSION if comparison and comparison.get('variant')=='research_budget_recovery' else 'control',
            "model_identity": brain.model_identity(args.brain) if args.brain else {},
            "brain_scope": args.brain_scope if args.brain else "rules",
            'production_memory': memory.identity() if memory else {},
            'learned_defense':defense_identity,
            "turn_limit": args.turns, "difficulty": args.new_game or args.difficulty or "unknown",
            "turn_accounting":turn_accounting.VERSION,
            "difficulty_verified": False, "start_id": args.start_id,
            "start_kind": "new_game_requested" if args.new_game else "paired_save_requested" if comparison else "resume",
            "comparison": {k:v for k,v in comparison.items() if k!='game_dir'} if comparison else {},
            "bot_random_seed": args.seed, "game_random_seed": "uncontrolled",
            "code": experiments.code_fingerprint(HERE),
            "model_settings": {"temperature": 0.2, "timeout_seconds": args.brain_timeout,
                               'warmup_timeout_seconds': max(120, args.brain_timeout),
                               "num_predict": 80,
                               "num_gpu": 0 if args.brain_cpu else "auto"},
            "python": sys.version, "platform": sys.platform,
        })
        log(f"Experiment recording: {recorder.directory}")
        # Parallel workers must never overwrite each other's screenshots or
        # game_report.txt. Keep diagnostics with the episode they describe.
        LOG_DIR = str(recorder.directory / 'diagnostics')
        os.makedirs(LOG_DIR, exist_ok=True)
    reason = "startup_failed"
    try:
        hwnd = winio.find_dosbox(args.dosbox_pid) if args.dosbox_pid else find_or_launch_dosbox()
        if not hwnd:
            reason = "dosbox_unavailable"
        else:
            winio.TARGET_HWND = hwnd
            ready = True
            if args.new_game:
                time.sleep(2)
                ready = start_new_game(hwnd, args.new_game, args.civilization)
            elif comparison:
                ready=start_saved_game(hwnd)
            if ready:
                wait_for_map(hwnd)
                bot = Bot(hwnd, args.turns, args.verbose, recorder=recorder)
                if args.new_game and args.civilization.lower()!='romans':
                    snapshot=bot.snap(max_age=0)
                    owner=bot.my_civ(snapshot) if snapshot is not None else None
                    actual=snapshot.civ_name(owner) if owner is not None else None
                    if not actual or actual.lower().rstrip('s')!=args.civilization.lower().rstrip('s'):
                        raise BotStop('civilization_verification_failed')
                    log(f'Fresh civilization verified: {actual} (slot {owner})')
                    if recorder:recorder.event('fresh_civilization_verified',requested=args.civilization,actual=actual,civ_id=owner)
                bot.production_memory = memory
                bot.defense_advisor = defense_advisor
                if defense_advisor and recorder:recorder.event('learned_defense_policy',**defense_identity)
                bot.bot_profile = args.bot_profile
                if args.bot_profile == surprise_attack.PROFILE:
                    bot.surprise_policy = surprise_attack.Policy(args.seed if args.seed is not None else random.getrandbits(64))
                bot.city_roads_policy = args.city_roads
                bot.experiment_variant = comparison.get("variant", "control") if comparison else args.exploration_policy
                bot.unit_readiness_enabled=not (comparison and comparison.get('rule')=='unit_readiness'
                    and bot.experiment_variant=='control')
                if recorder:recorder.event('unit_readiness_policy',enabled=bot.unit_readiness_enabled,
                    policy=unit_readiness.VERSION,pass_seconds=unit_readiness.PASS_SECONDS,
                    stall_seconds=unit_readiness.STALL_SECONDS,poll_seconds=unit_readiness.POLL_SECONDS)
                bot.reuse_viewport_across_units=bool(comparison and comparison.get('rule')=='viewport_selection'
                    and bot.experiment_variant=='viewport_selection')
                bot.quick_selection_enabled=bool(bot.reuse_viewport_across_units or (comparison and comparison.get('rule')=='quick_selection'
                    and bot.experiment_variant=='quick_selection'))
                if recorder:recorder.event('quick_selection_policy',enabled=bot.quick_selection_enabled,
                    policy=quick_selection.VIEWPORT_VERSION if bot.reuse_viewport_across_units else quick_selection.VERSION,
                    reuse_viewport_across_units=bot.reuse_viewport_across_units,
                    max_age=quick_selection.MAX_AGE,normal_input_timing=True)
                bot.fast_controller = bool(comparison and comparison.get('rule')=='fast_controller'
                    and bot.experiment_variant=='fast_controller')
                if recorder:
                    recorder.event('controller_timing_policy',enabled=bot.fast_controller,
                        ordinary_poll_seconds=.05 if bot.fast_controller else .15,
                        diplomacy_stable_poll_seconds=.15,immediate_key_guard=True,key_hold_changed=False)
                bot.expansion_priority_v2 = expansion_policy.enabled(comparison)
                if recorder:
                    recorder.event('founding_priority_policy',enabled=bot.expansion_priority_v2,
                        policy=expansion_policy.VERSION if bot.expansion_priority_v2 else 'early_four_cities_v1',
                        early_city_target=expansion_policy.EARLY_CITIES)
                bot.donor_safety_experiment=bool(comparison and comparison.get('rule')==donor_safety.VARIANT)
                if bot.donor_safety_experiment and recorder:
                    recorder.event('donor_safety_policy',policy=donor_safety.VERSION,enabled=bot.experiment_variant==donor_safety.VARIANT,
                        radius=donor_safety.RADIUS,learned_destination_ranking=False,defense_model_loaded=defense_advisor is not None)
                bot.monarchy_experiment = bool(comparison and comparison.get('rule') in (monarchy_trial.VARIANT,monarchy_trial.DELAY_VARIANT))
                bot.early_first_scout = not (comparison and comparison.get('rule')=='early_first_scout'
                    and bot.experiment_variant=='control')
                if recorder:
                    recorder.event('exploration_staffing_policy',
                        policy='early_first_land_scout_v1' if bot.early_first_scout else 'full_garrison_scouts',
                        first_scout_priority=bot.early_first_scout)
                bot.difficulty = args.new_game or args.difficulty or 'unknown'
                bot.status_file, bot.stop_file = args.status_file, args.stop_file
                if comparison:
                    snapshot=bot.snap(max_age=0)
                    if snapshot is None:raise BotStop('comparison_state_unreadable')
                    bot.me=snapshot.civ_id(ready)
                    if bot.me not in range(1,8):raise BotStop('comparison_player_unidentified')
                    if comparison.get('kind')=='ab_rule' and comparison.get('rule') not in ('early_city_roads','research_budget_recovery','fast_controller','quick_selection','viewport_selection','unit_readiness',defense_trial.VARIANT,donor_safety.VARIANT) and len(snapshot.cities(bot.me))!=1:
                        raise BotStop('comparison_requires_one_city')
                    if comparison.get('rule')==donor_safety.VARIANT and len(snapshot.cities(bot.me))<2:
                        raise BotStop('donor_comparison_requires_two_cities')
                    if comparison.get('rule')==defense_trial.VARIANT and not defense_trial.valid_start(snapshot.cities(bot.me)):
                        raise BotStop('defense_comparison_requires_three_cities')
                    if comparison.get('rule')=='early_city_roads' and not 2<=len(snapshot.cities(bot.me))<=5:
                        raise BotStop('comparison_requires_two_to_five_cities')
                    recorder.event('comparison_start_verified',state_sha256=paired_comparison.initial_fingerprint(snapshot),
                                   year=snapshot.year,native_turn=snapshot.native_turn,turn_accounting=turn_accounting.VERSION,
                                   start_id=args.start_id,save_sha256=comparison['save_sha256'],
                                   map_sha256=comparison['map_sha256'],player_civ_id=bot.me)
                bot.heartbeat("warming_up")
                bot.brain_scope = args.brain_scope
                if args.brain:
                    bot.brain = brain.Brain(args.brain, log=log, timeout=args.brain_timeout)
                    bot.brain.cpu_only = args.brain_cpu
                    bot.brain.status = bot.heartbeat
                    if args.brain_scope == "all":
                        bot.strategist.brain = bot.brain
                    log(f"Brain: {args.brain}, scope {args.brain_scope} (warming up...)")
                    bot.brain.warmup()
                reason = bot.run() or "unknown_stop"
    except BotStop as exc:
        reason = exc.reason
        log(f"Stopped: {reason}.")
    except KeyboardInterrupt:
        reason = "user_stop"
        log("Stopped.")
    except Exception as exc:
        reason = "fatal_error"
        if recorder:
            recorder.event("fatal_error", error=repr(exc))
        raise
    finally:
        if recorder:
            recorder.finish(reason, terminated=reason == "defeat")
            log(f"Experiment summary: {recorder.directory / 'summary.json'}")
    if getattr(sys, "frozen", False) and not args.no_wait:
        input("\nPress Enter to close this window.")


def find_or_launch_dosbox():
    hwnd = winio.find_dosbox()
    if hwnd:
        return hwnd
    if not os.path.exists(DOSBOX_EXE):
        log(f"DOSBox not found at {DOSBOX_EXE}. Start Civilization yourself, "
            "then run this again.")
        return None
    log("Starting DOSBox...")
    subprocess.Popen([DOSBOX_EXE], cwd=os.path.dirname(DOSBOX_EXE))
    for _ in range(60):
        time.sleep(0.5)
        hwnd = winio.find_dosbox()
        if hwnd:
            return hwnd
    log("DOSBox window didn't appear.")
    return None


LEVELS = ["chieftain", "warlord", "prince", "king", "emperor"]


def start_saved_game(hwnd):
    """Load the sole save in an isolated drive; never fall back to a new game."""
    if not winio.focus(hwnd) or Frame(winio.capture(hwnd)).in_game():
        return False
    time.sleep(4)
    for key,pause in (('1',4),('4',4),('1',6),('l',3)):
        winio.key(key);time.sleep(pause)
    import paired_comparison
    intro_keys=load_keys=0
    for _ in range(30):
        frame=Frame(winio.capture(hwnd))
        text=' '.join(t for ink in (BLACK,(235,235,235)) for _,_,t in menus.rows(frame,ink=ink))
        if 'Which drive contains your saved game files?' in text:
            break
        if paired_comparison.saved_title_screen(frame) and intro_keys<2:
            winio.key('space');intro_keys+=1
        elif 'Load a Saved Game' in text and load_keys<2:
            selected=paired_comparison.load_menu_selection(frame)
            if selected is not None:
                for _ in range(abs(selected-1)):
                    winio.key('down' if selected<1 else 'up');time.sleep(.2)
                time.sleep(.4)
                verified=Frame(winio.capture(hwnd))
                if paired_comparison.load_menu_selection(verified)==1:
                    winio.key('enter');load_keys+=1
        time.sleep(1)
    frame.img.resize((640,400),0).save(os.path.join(LOG_DIR,'load_menu.png'))
    log('Saved-start loader screen: '+text[:1200])
    if 'Which drive contains your saved game files?' not in text:
        return False
    winio.key('c');winio.key('enter');time.sleep(3)
    frame=Frame(winio.capture(hwnd))
    frame.img.resize((640,400),0).save(os.path.join(LOG_DIR,'load_files.png'))
    text=' '.join(t for ink in (BLACK,(235,235,235)) for _,_,t in menus.rows(frame,ink=ink))
    log('Saved-start selection screen: '+text[:1600])
    import paired_comparison
    civilization=paired_comparison.saved_civilization(frame)
    if not civilization:return False
    winio.key('enter')
    for _ in range(60):
        time.sleep(1)
        frame=Frame(winio.capture(hwnd))
        if frame.is_map_view() or frame.is_city_screen() or frame.is_diplomacy():return civilization
    frame.img.resize((640,400),0).save(os.path.join(LOG_DIR,'load_not_ready.png'))
    return False


def start_new_game(hwnd, level, civilization='Romans'):
    """Drive Civ's startup: VGA, AdLib sound, mouse, then a new game at
    the chosen difficulty with default settings."""
    if not winio.focus(hwnd):
        log("Couldn't bring DOSBox to the front.")
        return False
    if Frame(winio.capture(hwnd)).in_game():
        log("A game is already open. Resume without --new-game; setup was not sent.")
        return False
    for _ in range(10):                 # DOSBox's autoexec may start it
        if winio.game_running(hwnd):
            break
        time.sleep(0.5)
    if not winio.game_running(hwnd):
        log("Starting Civilization...")
        winio.type_text("civ")
        winio.key("enter")
        time.sleep(3)
    log(f"Setting up a new {level.title()} game...")
    # Starting two emulators can delay the initial hardware menus beyond the
    # title change. Early keys otherwise spill into the next menu (including
    # the unsupported Tandy graphics option). Give each startup stage time.
    time.sleep(4)
    for k, pause in (("1", 4), ("4", 4), ("1", 6), ("n", 5), ("space", 2)):
        winio.key(k)
        time.sleep(pause)
    # Wait for the white difficulty box while the world is generated.
    for i in range(120):
        frame = Frame(winio.capture(hwnd))
        if frame.is_map_view() and not frame.has_popup():
            log("Map already reached during setup - continuing from this position.")
            return True
        px = frame.px
        white = sum(px[x, y] == (255, 255, 255)
                    for x in range(170, 280, 3) for y in range(40, 150, 3))
        if white > 500:
            break
        if i % 5 == 4:
            winio.key("space")   # skips the intro once the world is ready
        time.sleep(1)
    else:
        log("Difficulty menu didn't appear.")
        return False
    for _ in range(LEVELS.index(level)):
        winio.key("down")
    for pause in (1,1):  # difficulty and rivals
        winio.key('enter');time.sleep(pause)
    if civilization.lower()!='romans':
        frame=Frame(winio.capture(hwnd))
        from fresh_civilization import choice
        hit=choice(frame,civilization)
        if hit is None:
            os.makedirs(LOG_DIR,exist_ok=True)
            frame.img.save(os.path.join(LOG_DIR,'civilization-menu-unmatched.png'))
            log(f'Civilization {civilization!r} not found in tribe menu; stopping setup.')
            return False
        winio.click(hwnd,hit[1]+3,hit[0]+3)
        time.sleep(1)
    else:
        winio.key('enter');time.sleep(1)
    for pause in (3,3):      # name and intro
        winio.key("enter")
        time.sleep(pause)
    return True


def wait_for_map(hwnd):
    """Let the person get through Civ's startup menus before taking over."""
    if Frame(winio.capture(hwnd)).in_game():
        return
    log("Waiting for the game map...")
    log("  In Civ's startup menus pick VGA, any sound, and")
    log("  '1. Mouse and Keyboard', then start or load a game.")
    while not Frame(winio.capture(hwnd)).in_game():
        time.sleep(1)
        if not user32.IsWindow(hwnd):
            raise KeyboardInterrupt
    log("Map found - taking over in 3 seconds.")
    time.sleep(3)


if __name__ == "__main__":
    main()
