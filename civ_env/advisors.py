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

_PROG_RE = re.compile(r"\((\d+)/(\d+)\)")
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


def _parse_gov_title(line: str) -> Optional[str]:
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
    gov_line = ocr.read_line(px, 40, 280, 18, ink=WHITE_INK, learn=False)
    government = _parse_gov_title(gov_line)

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

        prog_text = ocr.read_line(px, 165, 318, y, ink=GREY_PROGRESS_INK, learn=False)
        pm = _PROG_RE.search(prog_text)
        shields = int(pm.group(1)) if pm else None
        cost = int(pm.group(2)) if pm else None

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
    """Read government title and all known technologies (cyan) from the F6 screen."""
    rgb = normalize_frame(img)
    if not is_f6_science_report(rgb):
        return None
    px = rgb.load()
    gov_line = ocr.read_line(px, 40, 280, 18, ink=WHITE_INK, learn=False)
    government = _parse_gov_title(gov_line)

    known: set[str] = set()
    # Known techs are printed in 3 cyan columns starting at y=42 with 8px row pitch.
    col_bounds = ((0, 106), (104, 206), (204, 318))
    for y in range(42, 194, 8):
        for x0, x1 in col_bounds:
            text = ocr.read_line(px, x0, x1, y, ink=CYAN_TECH_INK, learn=False).strip()
            clean = text.replace("?", "").strip()
            if len(clean) < 4:
                continue
            if clean in menus.TECHS:
                known.add(clean)
            else:
                hit = difflib.get_close_matches(clean, menus.TECHS, n=1, cutoff=0.78)
                if hit:
                    known.add(hit[0])

    return F6ScienceReport(government=government, known_techs=frozenset(known))
