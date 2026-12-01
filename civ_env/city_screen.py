"""Pure-vision decoder for Civilization I's City Screen."""
from __future__ import annotations

import difflib
import math
import re
from typing import Optional

from PIL import Image

import ocr
from civ_env.panel import normalize_frame
from civ_env.types import CityScreenReading

HEADER_INK = (235, 235, 235)
_HEADER_RE = re.compile(r"^([A-Z?' .'-]+?)\s*\(POP:([0-9O,]+)\)")

CIV1_BUILDINGS_AND_WONDERS = (
    "PALACE", "BARRACKS", "GRANARY", "TEMPLE", "MARKETPLACE", "LIBRARY",
    "COURTHOUSE", "CITY WALLS", "AQUEDUCT", "BANK", "CATHEDRAL", "UNIVERSITY",
    "MASS TRANSIT", "COLOSSEUM", "FACTORY", "MFG. PLANT", "SDI DEFENSE",
    "RECYCLING CENTER", "POWER PLANT", "HYDRO PLANT", "NUCLEAR PLANT",
    "PYRAMIDS", "HANGING GARDENS", "COLOSSUS", "LIGHTHOUSE", "GREAT LIBRARY",
    "ORACLE", "GREAT WALL", "MAGELLAN'S EXPED", "MICHELANGELO'S",
    "COPERNICUS' OBS", "SHAKESPEARE'S", "ISAAC NEWTON'S", "J.S. BACH'S",
    "DARWIN'S VOYAGE", "HOOVER DAM", "WOMEN'S SUFFRAGE", "MANHATTAN PROJ",
    "UNITED NATIONS", "APOLLO PROGRAM", "SETI PROGRAM", "CURE FOR CANCER",
)


def pop_to_city_size(population_people: int) -> Optional[int]:
    """Invert Civ I's triangular city population formula: 10,000 * n * (n + 1) / 2."""
    if population_people <= 0 or population_people % 10000 != 0:
        return None
    tri = (population_people // 10000) * 2
    n = int(math.isqrt(tri))
    if n * (n + 1) == tri:
        return n
    return None


def is_city_screen(img: Image.Image) -> bool:
    """Detect Civ I's blue city management screen via its header & bottom buttons."""
    rgb = normalize_frame(img)
    px = rgb.load()
    # Blue city screen top bar and right building frame; red EXIT button at bottom right.
    exit_red = sum(
        px[x, y][0] > 180 and px[x, y][1] < 90 and px[x, y][2] < 90
        for x in range(286, 315, 2)
        for y in range(191, 198, 2)
    )
    if exit_red < 20:
        return False
    blue_panel = sum(
        px[x, y][2] > 160 and px[x, y][0] < 130
        for x in range(10, 120, 6)
        for y in range(120, 185, 6)
    )
    return blue_panel >= 60


def decode_city_screen(img: Image.Image) -> Optional[CityScreenReading]:
    """Decode city name, population/size, and visible buildings from a City Screen."""
    rgb = normalize_frame(img)
    if not is_city_screen(rgb):
        return None
    px = rgb.load()

    header = ocr.read_line(px, 40, 210, 2, h=5, ink=HEADER_INK, font="small", learn=False).strip()
    m = _HEADER_RE.search(header)
    if not m:
        return None
    raw_name = m.group(1).strip()
    pop_str = m.group(2).replace("O", "0").replace(",", "")
    pop_people = int(pop_str) if pop_str.isdigit() else None
    size = pop_to_city_size(pop_people) if pop_people is not None else None

    buildings: list[str] = []
    # Right-side improvement list sits at y = 4, 10, 16, ..., 94 (6-px pitch)
    for y in range(4, 94, 6):
        row = ocr.read_line(px, 232, 306, y, h=5, ink=HEADER_INK, font="small", learn=False)
        cleaned = row.replace("?", " ").strip()
        if len(cleaned) < 4:
            continue
        hit = difflib.get_close_matches(cleaned, CIV1_BUILDINGS_AND_WONDERS, n=1, cutoff=0.72)
        if hit and hit[0] not in buildings:
            buildings.append(hit[0])

    return CityScreenReading(
        name=raw_name.title(),
        population_people=pop_people,
        size=size,
        buildings=tuple(buildings),
    )
