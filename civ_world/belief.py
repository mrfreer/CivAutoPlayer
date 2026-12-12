"""Persistent, fog-of-war-safe world state built strictly from VisionObservations."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Tuple

import numpy as np

from civ_env.minimap import BORDER, CITY, LAND, OCEAN, UNEXPLORED, WORLD_H, WORLD_W, register_minimap
from civ_env.types import ActiveUnitReading, ScreenKind, VisionObservation


@dataclass
class CityBelief:
    name: str
    size: Optional[int] = None
    population_people: Optional[int] = None
    buildings: set[str] = field(default_factory=set)
    current_production: Optional[str] = None
    last_seen_production: Optional[str] = None
    last_seen_shields: Optional[int] = None
    last_seen_year: Optional[int] = None
    stalled_f1_checks: int = 0


class WorldBelief:
    """Agent's internal memory of the world, updated purely from screen frames."""

    def __init__(self) -> None:
        self.minimap_grid: np.ndarray = np.zeros((WORLD_H, WORLD_W), dtype=np.uint8)
        self.minimap_initialized: bool = False
        self.minimap_offset: Optional[Tuple[int, int]] = None  # (ox, oy) of last observed minimap
        self.last_registration_agreement: Optional[float] = None

        self.year: Optional[int] = None
        self.year_text: Optional[str] = None
        self.turns_observed: int = 0
        self.population_people: Optional[int] = None
        self.gold: Optional[int] = None
        self.lux_rate: Optional[int] = None
        self.tax_rate: Optional[int] = None
        self.science_rate: Optional[int] = None
        self.government: Optional[str] = None
        self.current_research: Optional[str] = None
        self.known_techs: set[str] = set()

        self.active_unit: Optional[ActiveUnitReading] = None
        self.cities: dict[str, CityBelief] = {}
        self.last_screen: ScreenKind = ScreenKind.UNKNOWN

    @property
    def explored_tiles(self) -> int:
        return int((self.minimap_grid != UNEXPLORED).sum())

    @property
    def camera_center(self) -> Optional[Tuple[int, int]]:
        """World-frame center (x, y) of the last registered minimap viewport."""
        return self._last_camera_center

    _last_camera_center: Optional[Tuple[int, int]] = None

    def update(self, obs: VisionObservation) -> None:
        """Ingest one pure-vision ``VisionObservation`` into the belief state."""
        self.last_screen = obs.screen

        if obs.panel is not None:
            p = obs.panel
            if p.year is not None:
                if self.year is not None and p.year != self.year:
                    self.turns_observed += 1
                elif self.year is None:
                    self.turns_observed = 1
                self.year = p.year
                self.year_text = p.year_text
            if p.population_people is not None:
                self.population_people = p.population_people
            if p.gold is not None:
                self.gold = p.gold
            if p.lux_rate is not None:
                self.lux_rate = p.lux_rate
            if p.tax_rate is not None:
                self.tax_rate = p.tax_rate
            if p.science_rate is not None:
                self.science_rate = p.science_rate
            self.active_unit = p.active_unit

        if obs.minimap is not None:
            self._ingest_minimap(obs.minimap)

        if obs.city_screen is not None:
            cs = obs.city_screen
            entry = self.cities.setdefault(cs.name, CityBelief(name=cs.name))
            if cs.size is not None:
                entry.size = cs.size
            if cs.population_people is not None:
                entry.population_people = cs.population_people
            entry.buildings.update(cs.buildings)
            entry.last_seen_year = self.year

    def _ingest_minimap(self, mini) -> None:
        if mini.explored_pixels == 0:
            return

        if not self.minimap_initialized:
            ox, oy = 1, 1
            agreement = 1.0
            self.minimap_initialized = True
        else:
            match = register_minimap(
                self.minimap_grid,
                mini,
                prior_offset=self.minimap_offset,
            )
            if match is None:
                return
            ox, oy, agreement = match

        self.minimap_offset = (ox, oy)
        self.last_registration_agreement = agreement

        # Merge newly observed explored pixels into the 80x50 persistent grid.
        oh, ow = mini.grid.shape
        for my in range(oh):
            wy = oy + my
            if not (0 <= wy < WORLD_H):
                continue
            row = mini.grid[my]
            for mx in range(ow):
                val = int(row[mx])
                if val in (OCEAN, LAND, CITY):
                    wx = (ox + mx) % WORLD_W
                    # Preserve CITY over LAND; never overwrite explored with UNEXPLORED/BORDER.
                    cur = int(self.minimap_grid[wy, wx])
                    if cur == UNEXPLORED or val == CITY or cur in (OCEAN, LAND):
                        if cur != CITY or val == CITY:
                            self.minimap_grid[wy, wx] = val

        if mini.viewport_box is not None:
            vx0, vy0, vx1, vy1 = mini.viewport_box
            cx = (ox + (vx0 + vx1) // 2) % WORLD_W
            cy = oy + (vy0 + vy1) // 2
            if 0 <= cy < WORLD_H:
                self._last_camera_center = (cx, cy)
