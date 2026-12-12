"""Explicit pure-vision Screen State Classifier and atomic frame observer.

Classifies any 320x200 Civ I frame into a single ``ScreenKind`` without reading
DOSBox RAM, assembling a typed ``VisionObservation``.
"""
from __future__ import annotations

import time
from typing import Optional

import numpy as np
from PIL import Image

import diplomacy
import menus
import production
import quiz
import scene_recognition
from civ_env.advisors import is_f1_city_status, is_f6_science_report
from civ_env.city_screen import decode_city_screen, is_city_screen
from civ_env.minimap import decode_minimap
from civ_env.panel import decode_panel, is_map_panel_present, normalize_frame
from civ_env.types import ScreenKind, VisionObservation


class _PixelFrame:
    """Lightweight adapter exposing ``.img`` and ``.px`` for existing screen helpers."""

    def __init__(self, img: Image.Image):
        self.img = normalize_frame(img)
        self.px = self.img.load()


def _is_transition_frame(rgb: Image.Image) -> bool:
    if rgb.getbbox() is None:
        return True
    px = rgb.load()
    # Palette-faded map transition (dimmed grey panel + dimmed cyan bar + dark border).
    if px[0, 4] == (0, 0, 0):
        dark = sum(
            r == g and 0 <= b - r <= 5 and 40 <= r <= 130
            for x in range(4, 76, 4)
            for y in range(150, 196, 4)
            for r, g, b in [px[x, y]]
        )
        header = sum(
            r < 30 and 60 < g < 220 and abs(g - b) < 15
            for x in range(4, 76, 2)
            for r, g, b in [px[x, 62]]
        )
        border = sum(
            r == g == b and 15 <= r <= 90
            for y in range(65, 196, 8)
            for r, g, b in [px[79, y]]
        )
        if dark > 80 and header >= 25 and border >= 12:
            return True
    bright = sum(
        max(px[x, y]) > 90
        for x in range(0, 320, 8)
        for y in range(0, 200, 8)
    )
    if bright < 15:
        # Don't confuse black-background centered announcements (e.g. "Aztecs build space ship.")
        # with a blank fade-to-black transition!
        mid_text = sum(
            px[x, y][0] >= 200 and px[x, y][1] >= 200 and px[x, y][2] >= 200
            for x in range(40, 280, 2)
            for y in range(84, 116, 2)
        )
        if mid_text >= 25:
            return False
        yellow_text = sum(
            px[x, y][0] > 200 and px[x, y][1] > 180 and px[x, y][2] < 120
            for x in range(20, 300, 2)
            for y in range(10, 160, 2)
        )
        if yellow_text >= 40:
            return False
        return True
    return False


def _has_white_popup(px) -> bool:
    """Detect modal white/light-grey dialog boxes drawn over the map area."""
    white = sum(
        px[x, y][0] >= 220 and px[x, y][1] >= 220 and px[x, y][2] >= 220
        for x in range(88, 308, 4)
        for y in range(20, 184, 4)
    )
    return white >= 180


def _has_green_note_box(px) -> bool:
    """Detect Civ I's green or red-bordered '--- CIVILIZATION NOTE ---' banners."""
    # Bright-green (~(97,227,101)) or bright-red (~(247,85,85)) horizontal border lines
    # span ~200px across x=56..264 in y=12..42.
    for y in range(12, 42):
        bright_green = 0
        bright_red = 0
        for x in range(56, 265, 2):
            r, g, b = px[x, y]
            if r < 130 and g > 200 and 70 <= b <= 140:
                bright_green += 1
            elif r > 200 and g < 110 and b < 110:
                bright_red += 1
        if bright_green >= 70 or bright_red >= 70:
            return True
    return False


def _has_map_overlay_pixels(px) -> bool:
    """Fast pixel-only screen gate: True if any dialog/menu/note box is drawn over the map."""
    if _has_green_note_box(px):
        return True
    # Menus & popups over the map draw large contiguous white (235,235,235) or
    # dialog-grey (138,138,142)/(154,154,154) rectangles inside x=84..312, y=16..188.
    white = 0
    grey = 0
    for y in range(16, 188, 4):
        for x in range(84, 312, 4):
            r, g, b = px[x, y]
            if r >= 220 and g >= 220 and b >= 220:
                white += 1
            elif (r, g, b) in ((138, 138, 142), (154, 154, 154)):
                grey += 1
    return white >= 100 or grey >= 60


def _is_danger_fullscreen(frame: _PixelFrame) -> bool:
    """Detect fullscreen Save/AutoSave/Load disk prompts ('Press Escape to cancel.')."""
    for needle in ("Save Game", "Escape to cancel", "drive contains"):
        if menus.find_text(frame, needle, x0=40, x1=290, y0=50, y1=160, ink=menus.INK) is not None:
            return True
    return False


def _is_palace_screen(frame: _PixelFrame) -> bool:
    """Detect Civ I's Palace improvement screens ('Which section...', 'Select new section.')."""
    for ink in ((255, 255, 255), (235, 235, 235)):
        if menus.find_text(frame, "section", x0=30, x1=260, y0=0, y1=40, ink=ink) is not None:
            return True
        if menus.find_text(frame, "architecture", x0=20, x1=300, y0=0, y1=60, ink=ink) is not None:
            return True
    return False


def _find_small_text(frame: _PixelFrame, needle: str, *, x0: int, x1: int, y0: int, y1: int, ink: tuple[int, int, int]) -> Optional[tuple[int, int]]:
    """Scan a region in Civ I's 5px small-caps font for ``needle`` (case-insensitive)."""
    import ocr
    want = needle.upper()
    px = frame.px
    for y in range(y0, max(y0, y1 - 5)):
        line = ocr.read_line(px, x0, x1, y, h=5, ink=ink, learn=False, font="small")
        idx = line.upper().find(want)
        if idx >= 0:
            segs = ocr.segment(px, x0, x1, y, 5, ink=ink)
            x = segs[idx][0] if idx < len(segs) else x0
            return (y, x)
    return None


SPACESHIP_NAVY = (0, 0, 48)
SPACESHIP_RED = (170, 0, 0)


def _is_spaceship_screen(frame: _PixelFrame) -> bool:
    """Detect Civ I's Spaceship assembly/launch screen and Launch confirmation dialog.

    Verified against live capture (tests/fixtures/spaceship_screen.png):
    - Space viewport (x=0..240, y=8..200) is dark navy ``(0, 0, 48)``.
    - Top title bar (y=0..8) and right HUD sidebar (x=240..320) are white ``(255, 255, 255)``
      with dark navy ``(0, 0, 48)`` text ('Population:', 'Mass:', 'Flight Time:', 'Prob. of Succe').
    """
    # 1. Launch confirmation dialog ("Confirm spaceship launch. / No Launch / Launch CONFIRMED!")
    for ink in (menus.INK, SPACESHIP_NAVY, (235, 235, 235), (255, 255, 255)):
        if menus.find_text(frame, "Confirm spaceship", x0=20, x1=300, y0=10, y1=190, ink=ink) is not None:
            return True
        if menus.find_text(frame, "Launch CONFIRMED", x0=20, x1=300, y0=10, y1=190, ink=ink) is not None:
            return True

    # 2. Fast exact pixel signature: dark navy (0,0,48) spacefield + white (255,255,255) right sidebar
    arr = np.asarray(frame.img)
    space_box = arr[12:196:4, 4:236:4]
    navy_frac = float(
        ((space_box[:, :, 0] == 0) & (space_box[:, :, 1] == 0) & (space_box[:, :, 2] == 48)).mean()
    )
    side_box = arr[10:196:4, 242:318:4]
    white_side_frac = float(
        ((side_box[:, :, 0] >= 245) & (side_box[:, :, 1] >= 245) & (side_box[:, :, 2] >= 245)).mean()
    )
    if navy_frac >= 0.40 and white_side_frac >= 0.55:
        for needle in ("Population:", "Flight Time:", "Prob. of", "Mass:"):
            if menus.find_text(frame, needle, x0=238, x1=320, y0=8, y1=140, ink=SPACESHIP_NAVY) is not None:
                return True
    return False


def is_hall_of_fame_screen(img: Image.Image) -> bool:
    """Detect Civ I's 'CIVILIZATION / HALL OF FAME' final rating screen."""
    frame = _PixelFrame(img)
    arr = np.asarray(frame.img)
    light_bg = float(((arr[::4, ::4, 0] >= 225) & (arr[::4, ::4, 1] >= 225) & (arr[::4, ::4, 2] >= 225)).mean())
    if light_bg < 0.65:
        return False
    return (
        menus.find_text(frame, "HALL OF FAME", x0=60, x1=260, y0=4, y1=40, ink=menus.INK) is not None
        or menus.find_text(frame, "CIVILIZATION RATING", x0=20, x1=300, y0=30, y1=180, ink=(247, 85, 85)) is not None
    )


def is_space_cutscene_frame(img: Image.Image) -> bool:
    """Detect Civ I's deep-space golden serif cutscene (launch / Alpha Centauri arrival)."""
    arr = np.asarray(normalize_frame(img))
    dark_space = float(((arr[::4, ::4, 0] < 30) & (arr[::4, ::4, 1] < 25) & (arr[::4, ::4, 2] < 50)).mean())
    if dark_space < 0.75:
        return False
    yellow_px = int(((arr[:160:2, :, 0] > 200) & (arr[:160:2, :, 1] > 180) & (arr[:160:2, :, 2] < 120)).sum())
    return yellow_px >= 40


def _is_victory_screen(frame: _PixelFrame) -> bool:
    """Detect Alpha Centauri spaceship arrival or Conquest victory screen."""
    for ink in (
        (255, 255, 255),
        (235, 235, 235),
        (255, 255, 85),
        (247, 247, 85),
        (12, 227, 235),
        SPACESHIP_NAVY,
        SPACESHIP_RED,
        menus.INK,
    ):
        for phrase in (
            "Alpha Centauri",
            "reach Alpha",
            "arrived at",
            "landed on",
            "conquered the",
        ):
            if menus.find_text(frame, phrase, x0=0, x1=318, y0=0, y1=196, ink=ink) is not None:
                return True
    # Also catch Civ I Spaceship screen showing "Landed!" in the right HUD sidebar
    arr = np.asarray(frame.img)
    space_box = arr[12:196:4, 4:236:4]
    navy_frac = float(
        ((space_box[:, :, 0] == 0) & (space_box[:, :, 1] == 0) & (space_box[:, :, 2] == 48)).mean()
    )
    side_box = arr[10:196:4, 242:318:4]
    white_side_frac = float(
        ((side_box[:, :, 0] >= 245) & (side_box[:, :, 1] >= 245) & (side_box[:, :, 2] >= 245)).mean()
    )
    if navy_frac >= 0.40 and white_side_frac >= 0.55:
        for ink in (SPACESHIP_NAVY, SPACESHIP_RED, menus.INK):
            if menus.find_text(frame, "Landed!", x0=238, x1=320, y0=116, y1=196, ink=ink) is not None:
                return True
    return False


def _is_newspaper_or_continue(frame: _PixelFrame) -> bool:
    """Detect Civ I's half-screen Newspaper ('EXTRA!'), 'Press any key', or black-screen notices."""
    arr = np.asarray(frame.img)
    top = arr[:96:4, ::4, :]
    bot = arr[104::4, ::4, :]
    top_light = float(((top[:, :, 0] >= 225) & (top[:, :, 1] >= 225) & (top[:, :, 2] >= 225)).mean())
    bot_light = float(((bot[:, :, 0] >= 225) & (bot[:, :, 1] >= 225) & (bot[:, :, 2] >= 225)).mean())
    if top_light >= 0.70 and bot_light < 0.40:
        return True
    if menus.find_text(frame, "Press any key", x0=60, x1=260, y0=100, y1=180, ink=(235, 235, 235)) is not None:
        return True
    # Centered white announcement on a mostly black or dark-navy screen
    # (e.g. "Aztecs build space ship." or "Romans LAUNCH space ship! Estimate arrival in 1959.")
    dark_frac = float(((arr[::4, ::4, 0] <= 20) & (arr[::4, ::4, 1] <= 20) & (arr[::4, ::4, 2] <= 55)).mean())
    if dark_frac >= 0.85:
        mid_white = int(((arr[80:120:2, 40:280:2, 0] >= 200) & (arr[80:120:2, 40:280:2, 1] >= 200) & (arr[80:120:2, 40:280:2, 2] >= 200)).sum())
        if mid_white >= 25:
            return True
    # Deep-space launch / arrival cutscene ("set forth on a journey" — yellow text on dark indigo space)
    if is_space_cutscene_frame(frame.img):
        return True
    return False


def classify_screen(img: Image.Image) -> ScreenKind:
    """Classify a single 320x200 Civ I frame into an explicit ScreenKind."""
    frame = _PixelFrame(img)
    # Check dark-grey F1 City Status before transition-fade check (F1 uses (77,77,77) bg).
    if is_f1_city_status(frame.img):
        return ScreenKind.ADVISOR_F1
    if _is_transition_frame(frame.img):
        return ScreenKind.TRANSITION

    map_panel = is_map_panel_present(frame.px)
    if map_panel and not _has_map_overlay_pixels(frame.px):
        # Fast path (~1 ms): plain map view with no dialog/menu overlay.
        return ScreenKind.MAP

    # 1. Fullscreen terminal / special scenes (only needed when not a plain map view)
    if not map_panel:
        if scene_recognition.ending(frame) is not None:
            return ScreenKind.DEFEAT
        if _is_victory_screen(frame):
            return ScreenKind.VICTORY
        if _is_spaceship_screen(frame):
            return ScreenKind.SPACESHIP
        if is_city_screen(frame.img):
            # A short Production Menu opened via CHANGE leaves the bottom-left blue panel
            # and red EXIT button visible behind the grey dialog box — check menu first!
            if _has_map_overlay_pixels(frame.px):
                prod = production.read_menu(frame)
                if prod is not None and prod[1]:
                    return ScreenKind.PRODUCTION_MENU
            return ScreenKind.CITY
        if is_f1_city_status(frame.img):
            return ScreenKind.ADVISOR_F1
        if is_f6_science_report(frame.img):
            return ScreenKind.ADVISOR_F6
        if _is_danger_fullscreen(frame):
            return ScreenKind.POPUP
        if _is_palace_screen(frame):
            return ScreenKind.INFORMATIONAL
        if (
            quiz.result(frame) is None
            and menus.find_text(frame, "pictured below") is not None
            and len(quiz.read_options(frame)) >= 3
        ):
            return ScreenKind.QUIZ
        if diplomacy.is_scene(frame):
            return ScreenKind.DIPLOMACY
        if scene_recognition.informational(frame) is not None:
            return ScreenKind.INFORMATIONAL
        if _is_newspaper_or_continue(frame):
            return ScreenKind.INFORMATIONAL

    # 2. Structured menus (can appear over map or city screen)
    prod = production.read_menu(frame)
    if prod is not None and prod[1]:
        return ScreenKind.PRODUCTION_MENU
    sci = menus.read_science_menu(frame)
    if sci:
        return ScreenKind.SCIENCE_MENU
    gov = menus.read_government_menu(frame)
    if gov:
        return ScreenKind.GOVERNMENT_MENU
    if menus.city_name_dialog(frame) is not None:
        return ScreenKind.CITY_NAME_DIALOG

    # 3. Map view vs map-overlay popup (also check victory announcement overlays!)
    if map_panel:
        if _is_victory_screen(frame):
            return ScreenKind.VICTORY
        if (
            _has_green_note_box(frame.px)
            or menus.unknown_city_dialog(frame) is not None
            or menus.map_dialog_bounds(frame) is not None
            or _has_white_popup(frame.px)
        ):
            return ScreenKind.POPUP
        return ScreenKind.MAP

    return ScreenKind.UNKNOWN


def observe_frame(img: Image.Image, captured_at: Optional[float] = None) -> VisionObservation:
    """Produce one atomic, pure-vision ``VisionObservation`` from a frame."""
    ts = time.monotonic() if captured_at is None else captured_at
    frame = _PixelFrame(img)
    kind = classify_screen(frame.img)

    panel = None
    minimap = None
    city = None
    menu_title = None
    menu_items: tuple[str, ...] = ()

    if kind == ScreenKind.CITY:
        city = decode_city_screen(frame.img)
    elif kind == ScreenKind.PRODUCTION_MENU:
        res = production.read_menu(frame)
        if res is not None:
            menu_title = res[0]
            menu_items = tuple(name for name, _, _ in res[1])
    elif kind == ScreenKind.SCIENCE_MENU:
        res = menus.read_science_menu(frame)
        if res is not None:
            menu_title = res[0]
            menu_items = tuple(name for name, _, _ in res[1])
    elif kind == ScreenKind.GOVERNMENT_MENU:
        res = menus.read_government_menu(frame)
        if res is not None:
            menu_title = res[0]
            menu_items = tuple(name for name, _, _ in res[1])

    if is_map_panel_present(frame.px):
        panel = decode_panel(frame.img)
        if kind == ScreenKind.MAP:
            minimap = decode_minimap(frame.img)

    return VisionObservation(
        screen=kind,
        captured_at=ts,
        panel=panel,
        minimap=minimap,
        city_screen=city,
        menu_title=menu_title,
        menu_items=menu_items,
    )
