"""Pure-vision decoder for Civ I's top-left status & active-unit panel.

Strictly read-only: all OCR calls pass ``learn=False`` so live perception never
mutates ``glyphs.json`` or writes to disk.
"""
from __future__ import annotations

import difflib
import re
from typing import Optional

from PIL import Image

import ocr
from civ_env.types import ActiveUnitReading, PanelReading

PANEL_X0, PANEL_X1 = 2, 78
PANEL_GREYS = {(138, 138, 142), (154, 154, 154)}

UNIT_NAMES = (
    "Settlers", "Militia", "Phalanx", "Legion", "Chariot", "Knights",
    "Catapult", "Cannon", "Musketeers", "Riflemen", "Cavalry", "Mech. Inf.",
    "Armor", "Artillery", "Fighter", "Bomber", "Nuclear", "Trireme", "Sail",
    "Frigate", "Ironclad", "Cruiser", "Transport", "Battleship", "Carrier",
    "Submarine", "Diplomat", "Caravan",
)

TERRAIN_NAMES = {
    "Grassland", "Plains", "Hills", "Forest", "Jungle", "Swamp", "Desert",
    "Tundra", "Arctic", "Mountains", "Ocean", "River",
}

IMPROVEMENT_NAMES = {
    "Road", "Railroad", "Irrigation", "Mine", "Fortress", "Pollution",
}

_POP_RE = re.compile(r"([\d,]+)")
_YEAR_RE = re.compile(r"(\d+)\s*(BC|AD)", re.IGNORECASE)
_GOLD_RATES_RE = re.compile(r"(\d+)[o0]?\s+(\d)\.(\d)\.(\d)")
_RATES_ONLY_RE = re.compile(r"(\d)\.(\d)\.(\d)")
_MOVES_RE = re.compile(r"Moves:\s*(\d+)(?:\.(\d))?", re.IGNORECASE)


def normalize_frame(img: Image.Image) -> Image.Image:
    """Return a crisp 320x200 RGB image using nearest-neighbor scaling."""
    rgb = img.convert("RGB")
    if rgb.size != (320, 200):
        rgb = rgb.resize((320, 200), Image.NEAREST)
    return rgb


def is_map_panel_present(px) -> bool:
    """True when the grey left status panel and black top menu bar are visible."""
    if px[0, 4] != (0, 0, 0):
        return False
    grey = sum(
        px[x, y] in PANEL_GREYS
        for x in range(4, 76, 4)
        for y in range(150, 196, 4)
    )
    if grey > 150:
        return True
    # Crowded stacked-unit icons can cover much of y=150..196; check the upper panel + border.
    upper_grey = sum(
        px[x, y] in PANEL_GREYS
        for x in range(4, 76, 4)
        for y in range(72, 148, 4)
    )
    border = sum(
        max(px[79, y]) < 90 and max(px[78, y]) > 100
        for y in range(60, 196, 4)
    )
    return (grey > 60 or upper_grey > 100) and border >= 20


def _parse_year(text: str) -> tuple[Optional[int], Optional[str]]:
    m = _YEAR_RE.search(text)
    if not m:
        return None, None
    num = int(m.group(1))
    era = m.group(2).upper()
    year = -num if era == "BC" else num
    return year, f"{num} {era}"


def _parse_moves(text: str) -> Optional[float]:
    m = _MOVES_RE.search(text)
    if not m:
        return None
    whole = int(m.group(1))
    frac = int(m.group(2)) if m.group(2) is not None else 0
    if frac == 1:
        return whole + 1.0 / 3.0
    if frac == 2:
        return whole + 2.0 / 3.0
    return float(whole)


def _match_unit_name(raw: str) -> Optional[str]:
    cleaned = raw.strip()
    if cleaned in UNIT_NAMES:
        return cleaned
    hit = difflib.get_close_matches(cleaned, UNIT_NAMES, n=1, cutoff=0.72)
    return hit[0] if hit else None


def _is_end_of_turn_panel(px) -> bool:
    """Detect 'End of Turn' / 'Press Return to continue' in the lower-left panel."""
    # In Civ I, the End of Turn prompt prints small text across y=123..147
    # with no standard unit header at y=99..115.
    top_ink = sum(
        max(px[x, y]) < 40
        for y in range(99, 118)
        for x in range(4, 74)
    )
    if top_ink >= 15:
        return False
    low_ink = sum(
        max(px[x, y]) < 40
        for y in range(120, 158)
        for x in range(4, 74)
    )
    return low_ink >= 45


def decode_panel(img: Image.Image) -> Optional[PanelReading]:
    """Decode the top-left status & active-unit panel from a 320x200 frame."""
    rgb = normalize_frame(img)
    px = rgb.load()
    if not is_map_panel_present(px):
        return None

    pop_line = ocr.read_line(px, PANEL_X0, PANEL_X1, 73, learn=False)
    year_line = ocr.read_line(px, PANEL_X0, PANEL_X1, 81, learn=False)
    rates_line = ocr.read_line(px, PANEL_X0, PANEL_X1, 89, learn=False)

    pop_match = _POP_RE.search(pop_line)
    pop_people = int(pop_match.group(1).replace(",", "")) if pop_match else None
    year, year_text = _parse_year(year_line)

    gold = lux = tax = sci = None
    gm = _GOLD_RATES_RE.search(rates_line)
    if gm:
        gold = int(gm.group(1))
        lux = 10 * int(gm.group(2))
        tax = 10 * int(gm.group(3))
        sci = 10 * int(gm.group(4))
    else:
        rm = _RATES_ONLY_RE.search(rates_line)
        if rm:
            lux = 10 * int(rm.group(1))
            tax = 10 * int(rm.group(2))
            sci = 10 * int(rm.group(3))

    # Active unit block: y = 99, 107, 115, 123, 131, 139, 147, 155
    unit_lines = [
        ocr.read_line(px, PANEL_X0, PANEL_X1, 99 + 8 * i, learn=False).strip()
        for i in range(8)
    ]
    active_unit = _parse_active_unit(unit_lines)
    end_of_turn = active_unit is None and _is_end_of_turn_panel(px)

    return PanelReading(
        population_people=pop_people,
        year=year,
        year_text=year_text,
        gold=gold,
        lux_rate=lux,
        tax_rate=tax,
        science_rate=sci,
        end_of_turn=end_of_turn,
        active_unit=active_unit,
    )


def _parse_active_unit(lines: list[str]) -> Optional[ActiveUnitReading]:
    if len(lines) < 3 or not lines[0] or not lines[1]:
        return None
    unit_type = _match_unit_name(lines[1])
    if unit_type is None:
        return None

    idx = 2
    veteran = False
    if idx < len(lines) and difflib.get_close_matches(lines[idx], ["Veteran"], n=1, cutoff=0.7):
        veteran = True
        idx += 1

    if idx >= len(lines):
        return None
    moves = _parse_moves(lines[idx])
    if moves is None:
        return None
    idx += 1

    home_city: Optional[str] = None
    terrain_name: Optional[str] = None
    improvements: list[str] = []

    for line in lines[idx:]:
        if not line:
            continue
        if line.startswith("(") and line.endswith(")"):
            word = line[1:-1].strip()
            t_hit = difflib.get_close_matches(word, list(TERRAIN_NAMES), n=1, cutoff=0.75)
            if t_hit and terrain_name is None:
                terrain_name = t_hit[0]
                continue
            i_hit = difflib.get_close_matches(word, list(IMPROVEMENT_NAMES), n=1, cutoff=0.75)
            if i_hit:
                improvements.append(i_hit[0])
                continue
        elif home_city is None and not line.startswith("("):
            home_city = line if line.upper() != "NONE" else None

    return ActiveUnitReading(
        civ_adj=lines[0],
        unit_type=unit_type,
        moves=moves,
        veteran=veteran,
        home_city=home_city,
        terrain=terrain_name,
        improvements=tuple(improvements),
        raw_lines=tuple(lines),
    )
