"""Pure-vision decoders for Civ I's F1 (City Status) and F6 (Science Report) screens.

Zero DOSBox RAM reads; all OCR uses ``learn=False`` against crisp 320x200 pixels.
"""
from __future__ import annotations

from dataclasses import dataclass
import difflib
import re
from typing import Optional

import numpy as np
from PIL import Image

import menus
import ocr
from civ_env.panel import normalize_frame
from civ_strategy.civ1_rules import CIV1_BUILDINGS, CIV1_SPACESHIP_PARTS, CIV1_WONDERS

WHITE_INK = (235, 235, 235)
GREY_PROGRESS_INK = (138, 138, 142)
CYAN_TECH_INK = (12, 227, 235)

F1_BG = (77, 77, 77)
F6_BG = (48, 77, 178)

_TITLE_TO_GOV = {
    "emperor": "Despotism",
    "king": "Monarchy",
    "queen": "Monarchy",
    "consul": "Republic",
    "president": "Democracy",
    "comrade": "Communism",
    "mr.": "Anarchy",
    "ms.": "Anarchy",
}

_ALL_PRODUCTION_NAMES = tuple(
    list(CIV1_BUILDINGS)
    + list(CIV1_WONDERS)
    + list(CIV1_SPACESHIP_PARTS)
    + [
        "Settlers", "Militia", "Phalanx", "Legion", "Chariot", "Knights",
        "Catapult", "Cannon", "Musketeers", "Riflemen", "Cavalry", "Mech. Inf.",
        "Armor", "Artillery", "Fighter", "Bomber", "Nuclear", "Trireme", "Sail",
        "Frigate", "Ironclad", "Cruiser", "Transport", "Battleship", "Carrier",
        "Submarine", "Diplomat", "Caravan",
    ]
)

_PROG_RE = re.compile(r"\((\d+)/(\d+)\)?")
_PROG_CLIPPED_RE = re.compile(r"\((\d+)/")
_SIZE_RE = re.compile(r"^(\d+)")


@dataclass(frozen=True)
class F1CityRow:
    name: str
    row_y: int
    size: Optional[int]
    production: Optional[str]
    shields: Optional[int] = None
    cost: Optional[int] = None


@dataclass(frozen=True)
class F1CityStatus:
    government: Optional[str]
    cities: tuple[F1CityRow, ...]


@dataclass(frozen=True)
class F6ScienceReport:
    government: Optional[str]
    known_techs: frozenset[str]


def _parse_gov_title(line: str, realm_line: str = "") -> Optional[str]:
    realm = realm_line.strip().lower()
    if realm:
        if "peoples republic" in realm or "people's republic" in realm or "communist" in realm:
            return "Communism"
        if "democracy" in realm:
            return "Democracy"
        if "republic" in realm:
            return "Republic"
        if "kingdom" in realm:
            return "Monarchy"
        if "empire" in realm:
            return "Despotism"
        if "anarchy" in realm:
            return "Anarchy"
    low = line.strip().lower()
    for title, gov in _TITLE_TO_GOV.items():
        if low.startswith(title + " ") or (" " + title + " ") in low:
            return gov
    return None


def is_f1_city_status(img: Image.Image) -> bool:
    """Detect the dark-grey F1 CITY STATUS advisor screen."""
    rgb = normalize_frame(img)
    arr = np.asarray(rgb)
    bg_match = (
        (arr[::4, ::4, 0] == F1_BG[0])
        & (arr[::4, ::4, 1] == F1_BG[1])
        & (arr[::4, ::4, 2] == F1_BG[2])
    )
    if float(bg_match.mean()) < 0.70:
        return False
    px = rgb.load()
    hdr = ocr.read_line(px, 80, 240, 2, ink=WHITE_INK, learn=False)
    return "CITY" in hdr.upper() and "STATUS" in hdr.upper()


def decode_f1_city_status(img: Image.Image) -> Optional[F1CityStatus]:
    """Read government title and all visible city rows from the F1 screen."""
    rgb = normalize_frame(img)
    if not is_f1_city_status(rgb):
        return None
    px = rgb.load()
    realm_line = ocr.read_line(px, 40, 280, 10, ink=WHITE_INK, learn=False)
    gov_line = ocr.read_line(px, 40, 280, 18, ink=WHITE_INK, learn=False)
    government = _parse_gov_title(gov_line, realm_line)

    rows: list[F1CityRow] = []
    for y in range(32, 192, 8):
        raw_name = ocr.read_line(px, 0, 78, y, ink=WHITE_INK, learn=False).strip()
        clean_name = raw_name.replace("?", "").strip()
        if len(clean_name) < 2:
            continue
        stats_text = ocr.read_line(px, 76, 110, y, ink=WHITE_INK, learn=False).strip()
        sm = _SIZE_RE.search(stats_text)
        size = int(sm.group(1)) if sm else None

        raw_prod = ocr.read_line(px, 165, 265, y, ink=WHITE_INK, learn=False).strip()
        prod_clean = raw_prod.replace("?", "").strip()
        prod: Optional[str] = None
        if prod_clean:
            if prod_clean in _ALL_PRODUCTION_NAMES:
                prod = prod_clean
            else:
                hit = difflib.get_close_matches(prod_clean, _ALL_PRODUCTION_NAMES, n=1, cutoff=0.7)
                prod = hit[0] if hit else prod_clean

        prog_text = ocr.read_line(px, 165, 320, y, ink=GREY_PROGRESS_INK, learn=False)
        pm = _PROG_RE.search(prog_text)
        shields = int(pm.group(1)) if pm else None
        cost = int(pm.group(2)) if pm else None
        if shields is None:
            cm = _PROG_CLIPPED_RE.search(prog_text)
            if cm:
                shields = int(cm.group(1))
        # Always trust authentic Civ I project shield cost if F1 right-edge clipped digits (e.g. "J.S. Bach's Cathedral (896/40")
        if prod and prod in CIV1_WONDERS:
            cost = CIV1_WONDERS[prod].shields
        elif prod and prod in CIV1_BUILDINGS:
            cost = CIV1_BUILDINGS[prod].shields
        elif prod and prod in CIV1_SPACESHIP_PARTS:
            cost = CIV1_SPACESHIP_PARTS[prod].shields

        rows.append(
            F1CityRow(
                name=clean_name,
                row_y=y,
                size=size,
                production=prod,
                shields=shields,
                cost=cost,
            )
        )

    return F1CityStatus(government=government, cities=tuple(rows))


def is_f6_science_report(img: Image.Image) -> bool:
    """Detect the blue F6 SCIENCE REPORT advisor screen."""
    rgb = normalize_frame(img)
    arr = np.asarray(rgb)
    bg_match = (
        (arr[::4, ::4, 0] == F6_BG[0])
        & (arr[::4, ::4, 1] == F6_BG[1])
        & (arr[::4, ::4, 2] == F6_BG[2])
    )
    if float(bg_match.mean()) < 0.65:
        return False
    px = rgb.load()
    hdr = ocr.read_line(px, 80, 240, 2, ink=WHITE_INK, learn=False)
    return "SCIENCE" in hdr.upper() and "REPORT" in hdr.upper()


def decode_f6_science_report(img: Image.Image) -> Optional[F6ScienceReport]:
    """Read government title and all known technologies (cyan & white) from F6."""
    rgb = normalize_frame(img)
    if not is_f6_science_report(rgb):
        return None
    px = rgb.load()
    realm_line = ocr.read_line(px, 40, 280, 10, ink=WHITE_INK, learn=False)
    gov_line = ocr.read_line(px, 40, 280, 18, ink=WHITE_INK, learn=False)
    government = _parse_gov_title(gov_line, realm_line)

    arr = np.asarray(rgb)
    h, w, _ = arr.shape
    known: set[str] = set()
    tech_norm = {"".join(t.split()).casefold(): t for t in menus.TECHS}
    tech_norm["geneticengineering"] = "Genetic Eng"

    def _match_tech(raw: str) -> Optional[str]:
        clean = raw.replace("?", "").strip()
        if len(clean) < 4:
            return None
        if clean in menus.TECHS:
            return clean
        norm_hit = tech_norm.get("".join(clean.split()).casefold())
        if norm_hit:
            return norm_hit
        hit = difflib.get_close_matches(clean, menus.TECHS, n=1, cutoff=0.78)
        return hit[0] if hit else None

    def _scan_columns(col_bounds: tuple[tuple[int, int], ...]) -> None:
        # Civ I's F6 Science Report packs late-game lists at a 7px row pitch while
        # ocr.LINE_H is 8px: row y+7 otherwise overlaps the top stroke of the next
        # same-colored tech name. Cropping each 7px strip onto an 8px F6_BG canvas
        # restores 100% character-exact OCR across both 8px ancient and 7px modern F6.
        for ink in (CYAN_TECH_INK, WHITE_INK):
            ink_mask = (
                (arr[:, :, 0] == ink[0])
                & (arr[:, :, 1] == ink[1])
                & (arr[:, :, 2] == ink[2])
            )
            for x0, x1 in col_bounds:
                col_w = x1 - x0
                blank_row = np.full((1, col_w, 3), F6_BG, dtype=np.uint8)
                row_counts = ink_mask[:, x0:x1].sum(axis=1)
                y = 34
                while y <= min(193, h - 7):
                    if row_counts[y] >= 2 and row_counts[y + 1] >= 2:
                        strip = Image.fromarray(np.vstack([arr[y : y + 7, x0:x1], blank_row]))
                        text = ocr.read_line(strip.load(), 0, col_w, 0, ink=ink, learn=False)
                        tech = _match_tech(text)
                        if tech is not None:
                            known.add(tech)
                            y += 6
                            continue
                    y += 1

    _scan_columns(((4, 104), (104, 204), (204, 318)))
    # Also scan 4-column bounds if a very late-game F6 switches layout
    if len(known) >= 56:
        _scan_columns(((0, 82), (78, 162), (158, 242), (238, 318)))

    return F6ScienceReport(government=government, known_techs=frozenset(known))
