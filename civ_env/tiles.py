"""Pure-vision 15x12 map viewport scanner (zero DOSBox RAM access).

Extracts explored/ocean/land, visible cities, tribal huts, and blinking active
unit screen coordinates directly from 320x200 RGB frames.
"""
from __future__ import annotations

from typing import Optional, Tuple

import numpy as np
from PIL import Image

import huts
from civ_env.panel import normalize_frame
from civ_env.types import TileSummary

MAP_X, MAP_Y, TILE = 80, 8, 16
COLS, ROWS = 15, 12


def _is_city_tile_arr(tile: np.ndarray) -> bool:
    """Detect any Civ I 16x16 city square (all civ colors, walled or unwalled).

    Civ I renders city tiles as a flat 3-to-4-color icon (civ light fill, civ
    dark trim, optional white highlight, and black outline/size digit) with a
    solid black 1px perimeter — completely distinct from multi-color terrain
    and unit sprites.
    """
    # Check outer 1px perimeter (60 pixels) is predominantly black
    perim = np.concatenate([tile[0, :], tile[15, :], tile[1:15, 0], tile[1:15, 15]], axis=0)
    perim_black = int(((perim[:, 0] == 0) & (perim[:, 1] == 0) & (perim[:, 2] == 0)).sum())
    if perim_black < 46:
        return False

    inner = tile[1:15, 1:15].reshape(-1, 3)  # 196 pixels
    packed = (
        (inner[:, 0].astype(np.int32) << 16)
        | (inner[:, 1].astype(np.int32) << 8)
        | inner[:, 2].astype(np.int32)
    )
    vals, counts = np.unique(packed, return_counts=True)
    # Exclude pure black (0)
    non_black = counts[vals != 0]
    if non_black.size == 0 or int(non_black.sum()) < 110:
        return False
    # City tiles use 2-3 flat non-black colors (light civ, dark civ, optional white highlight);
    # terrain or units have many distinct shades.
    top3 = int(np.sort(non_black)[-3:].sum())
    return top3 >= int(non_black.sum()) - 8 and int(non_black.max()) >= 55


def scan_viewport_tiles(img: Image.Image) -> tuple[TileSummary, ...]:
    """Scan all 15x12 visible map tiles in <3 ms using NumPy slicing."""
    rgb = normalize_frame(img)
    arr = np.asarray(rgb, dtype=np.int16)

    # Detect tribal villages using existing pure-vision sprite matcher.
    hut_squares: set[tuple[int, int]] = set()
    try:
        class _F:
            def __init__(self, image):
                self.img = image
                self.px = image.load()
        for sq in huts.visible_villages(_F(rgb)):
            hut_squares.add((int(sq[0]), int(sq[1])))
    except Exception:
        pass

    out: list[TileSummary] = []
    for row in range(ROWS):
        y0 = MAP_Y + row * TILE
        y1 = y0 + TILE
        for col in range(COLS):
            x0 = MAP_X + col * TILE
            x1 = x0 + TILE
            tile = arr[y0:y1, x0:x1]
            # Explored check: unexplored tiles are pure black (0,0,0)
            lit = int((tile.max(axis=2) > 15).sum())
            explored = lit >= 24
            if not explored:
                out.append(TileSummary(col=col, row=row, explored=False, is_ocean=False))
                continue

            # Ocean check on interior 12x12 to avoid coastline fringes
            core = tile[2:14, 2:14]
            r, g, b = core[:, :, 0], core[:, :, 1], core[:, :, 2]
            ocean_px = int(((b > r + 35) & (b > g + 25)).sum())
            is_ocean = ocean_px >= 60

            is_city = _is_city_tile_arr(tile)
            out.append(
                TileSummary(
                    col=col,
                    row=row,
                    explored=True,
                    is_ocean=is_ocean,
                    is_city=is_city,
                    has_hut=(col, row) in hut_squares,
                )
            )
    return tuple(out)


def locate_blinking_unit(
    img_a: Image.Image,
    img_b: Image.Image,
    min_changed_pixels: int = 24,
) -> Optional[Tuple[int, int]]:
    """Locate the blinking active unit tile from just 2 map frames."""
    a = np.asarray(normalize_frame(img_a), dtype=np.int16)
    b = np.asarray(normalize_frame(img_b), dtype=np.int16)
    diff = np.abs(a - b).max(axis=2) > 12

    best_score = 0
    best_pos: Optional[Tuple[int, int]] = None
    for row in range(ROWS):
        y0 = MAP_Y + row * TILE
        for col in range(COLS):
            x0 = MAP_X + col * TILE
            score = int(diff[y0 : y0 + TILE, x0 : x0 + TILE].sum())
            if score > best_score:
                best_score = score
                best_pos = (col, row)
    return best_pos if best_score >= min_changed_pixels else None
