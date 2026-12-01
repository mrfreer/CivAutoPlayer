"""Pure-vision minimap decoder and 2D wrapped-world viewport registration.

Civ I draws an 80x50-scale minimap in the top-left panel (interior x=1..78,
y=8..55 in 320x200 coordinates):
- Black (0,0,0): unexplored fog of war
- Blue ~(48,77,178): explored ocean
- Green ~(44,121,0): explored land
- White (235,235,235): viewport rectangle (15 tiles wide x 12 tiles tall)
- Other bright colors: cities / civilization markers

Because Civ I scrolls the minimap to keep the viewport near center, correlating
the explored land/ocean silhouette against the agent's persistent 80x50 belief
minimap recovers the exact camera offset (cam_x, cam_y) purely from pixels.
"""
from __future__ import annotations

from typing import Optional, Tuple

import numpy as np
from PIL import Image

from civ_env.panel import normalize_frame
from civ_env.types import MinimapReading

MINI_X0, MINI_X1 = 1, 79   # width 78
MINI_Y0, MINI_Y1 = 8, 56   # height 48

UNEXPLORED = 0
OCEAN = 1
LAND = 2
CITY = 3
BORDER = 4

WORLD_W, WORLD_H = 80, 50


def decode_minimap(img: Image.Image) -> MinimapReading:
    """Classify every pixel of the top-left minimap and locate its viewport box."""
    arr = np.asarray(normalize_frame(img), dtype=np.int16)
    patch = arr[MINI_Y0:MINI_Y1, MINI_X0:MINI_X1]  # shape (48, 78, 3)

    r, g, b = patch[:, :, 0], patch[:, :, 1], patch[:, :, 2]
    grid = np.zeros((48, 78), dtype=np.uint8)

    is_white = (r >= 220) & (g >= 220) & (b >= 220)
    is_black = (r <= 12) & (g <= 12) & (b <= 12)
    is_ocean = (~is_black) & (~is_white) & (b > r + 40) & (b > g + 30)
    is_land = (~is_black) & (~is_white) & (~is_ocean) & (g > r + 25) & (g > b + 25)
    is_other = (~is_black) & (~is_white) & (~is_ocean) & (~is_land)

    grid[is_ocean] = OCEAN
    grid[is_land] = LAND
    grid[is_other] = CITY
    grid[is_white] = BORDER

    viewport_box = _find_viewport_box(is_white)

    # White pixels outside the detected viewport rectangle are white-civ cities.
    if viewport_box is not None:
        vx0, vy0, vx1, vy1 = viewport_box
        on_rect = np.zeros_like(is_white)
        on_rect[vy0, vx0 : vx1 + 1] = True
        on_rect[vy1, vx0 : vx1 + 1] = True
        on_rect[vy0 : vy1 + 1, vx0] = True
        on_rect[vy0 : vy1 + 1, vx1] = True
        grid[is_white & (~on_rect)] = CITY

    land_n = int((grid == LAND).sum())
    ocean_n = int((grid == OCEAN).sum())
    city_n = int((grid == CITY).sum())
    return MinimapReading(
        grid=grid,
        viewport_box=viewport_box,
        explored_pixels=land_n + ocean_n + city_n,
        land_pixels=land_n,
        ocean_pixels=ocean_n,
        city_pixels=city_n,
    )


def _find_viewport_box(is_white: np.ndarray) -> Optional[Tuple[int, int, int, int]]:
    """Locate the white viewport rectangle (~17-19 px wide, ~10-12 px tall)."""
    row_sums = is_white.sum(axis=1)
    col_sums = is_white.sum(axis=0)
    cand_rows = [int(y) for y in np.where(row_sums >= 12)[0]]
    cand_cols = [int(x) for x in np.where(col_sums >= 8)[0]]
    if len(cand_rows) < 2 or len(cand_cols) < 2:
        return None
    best = None
    for i, y0 in enumerate(cand_rows):
        for y1 in cand_rows[i + 1 :]:
            if 8 <= (y1 - y0) <= 14:
                for j, x0 in enumerate(cand_cols):
                    for x1 in cand_cols[j + 1 :]:
                        if 14 <= (x1 - x0) <= 20:
                            score = (
                                int(is_white[y0, x0 : x1 + 1].sum())
                                + int(is_white[y1, x0 : x1 + 1].sum())
                                + int(is_white[y0 : y1 + 1, x0].sum())
                                + int(is_white[y0 : y1 + 1, x1].sum())
                            )
                            if best is None or score > best[0]:
                                best = (score, (x0, y0, x1, y1))
    return best[1] if best is not None and best[0] >= 40 else None


def register_minimap(
    world_grid: np.ndarray,
    observed: MinimapReading,
    prior_offset: Optional[Tuple[int, int]] = None,
    min_overlap: int = 12,
) -> Optional[Tuple[int, int, float]]:
    """Find (ox, oy, agreement) aligning ``observed.grid`` onto ``world_grid``.

    ``world_grid`` has shape ``(50, 80)`` with cell codes ``0=unexplored,
    1=ocean, 2=land, 3=city``. Horizontal axis wraps modulo 80; vertical axis
    clamps to ``0..2`` (since observed height is 48 and world height is 50) or
    allows small vertical shift ``-12..12`` when minimap scrolls vertically.

    Returns ``(ox, oy, agreement)`` such that observed pixel ``(mx, my)`` maps
    to world tile ``((ox + mx) % 80, oy + my)``, or ``None`` if insufficient
    explored overlap exists.
    """
    obs = observed.grid
    obs_land = obs == LAND
    obs_ocean = obs == OCEAN
    obs_known = obs_land | obs_ocean
    if int(obs_known.sum()) < min_overlap:
        return None

    w_land = world_grid == LAND
    w_ocean = world_grid == OCEAN
    w_known = w_land | w_ocean
    if int(w_known.sum()) < min_overlap:
        return None

    # Pre-tile world horizontally so any shift ox in 0..79 is a fast slice.
    w_land_2 = np.concatenate([w_land, w_land], axis=1)
    w_ocean_2 = np.concatenate([w_ocean, w_ocean], axis=1)
    w_known_2 = np.concatenate([w_known, w_known], axis=1)

    oh, ow = obs.shape  # 48, 78
    best_score = -1.0
    best_match: Optional[Tuple[int, int, float]] = None

    # Search vertical shifts oy in -15..17 and all wrapped horizontal shifts 0..79.
    for oy in range(-15, 18):
        wy0 = max(0, oy)
        wy1 = min(WORLD_H, oy + oh)
        if wy1 - wy0 < 10:
            continue
        my0 = wy0 - oy
        my1 = my0 + (wy1 - wy0)

        ol = obs_land[my0:my1]
        oo = obs_ocean[my0:my1]
        ok = obs_known[my0:my1]
        if int(ok.sum()) < min_overlap:
            continue

        for ox in range(WORLD_W):
            wk = w_known_2[wy0:wy1, ox : ox + ow]
            both = ok & wk
            overlap = int(both.sum())
            if overlap < min_overlap:
                continue
            agree = int(((ol & w_land_2[wy0:wy1, ox : ox + ow]) | (oo & w_ocean_2[wy0:wy1, ox : ox + ow])).sum())
            rate = agree / overlap
            if rate < 0.85:
                continue
            # Prefer high agreement and high overlap; tiny tie-breaker near prior.
            score = agree - 3.0 * (overlap - agree)
            if prior_offset is not None:
                dx = min((ox - prior_offset[0]) % WORLD_W, (prior_offset[0] - ox) % WORLD_W)
                dy = abs(oy - prior_offset[1])
                score -= 0.01 * (dx + dy)
            if score > best_score:
                best_score = score
                best_match = (ox, oy, rate)

    return best_match
