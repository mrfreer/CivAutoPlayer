"""Typed data contracts for the pure-vision environment adapter."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional, Tuple


class ScreenKind(str, Enum):
    MAP = "map"
    CITY = "city"
    PRODUCTION_MENU = "production_menu"
    SCIENCE_MENU = "science_menu"
    GOVERNMENT_MENU = "government_menu"
    DIPLOMACY = "diplomacy"
    QUIZ = "quiz"
    CITY_NAME_DIALOG = "city_name_dialog"
    ADVISOR_F1 = "advisor_f1"
    ADVISOR_F6 = "advisor_f6"
    SPACESHIP = "spaceship"
    POPUP = "popup"
    INFORMATIONAL = "informational"
    DEFEAT = "defeat"
    VICTORY = "victory"
    TRANSITION = "transition"
    UNKNOWN = "unknown"


class ActionStatus(str, Enum):
    VERIFIED = "verified"
    HANDOFF = "handoff"
    UNCHANGED = "unchanged"
    FAILED = "failed"
    TIMEOUT = "timeout"


@dataclass(frozen=True)
class ActionResult:
    action: str
    status: ActionStatus
    before_screen: ScreenKind
    after_screen: ScreenKind
    elapsed_s: float = 0.0
    attempts: int = 1
    reason: str = ""
    details: dict[str, Any] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.status in (ActionStatus.VERIFIED, ActionStatus.HANDOFF)


@dataclass(frozen=True)
class ActiveUnitReading:
    civ_adj: str
    unit_type: str
    moves: float
    veteran: bool = False
    home_city: Optional[str] = None
    terrain: Optional[str] = None
    improvements: Tuple[str, ...] = ()
    raw_lines: Tuple[str, ...] = ()


@dataclass(frozen=True)
class PanelReading:
    population_people: Optional[int] = None
    year: Optional[int] = None
    year_text: Optional[str] = None
    gold: Optional[int] = None
    lux_rate: Optional[int] = None
    tax_rate: Optional[int] = None
    science_rate: Optional[int] = None
    end_of_turn: bool = False
    active_unit: Optional[ActiveUnitReading] = None


@dataclass(frozen=True)
class MinimapReading:
    """Decoded 78x48 minimap patch from the top-left panel (x=1..78, y=9..56).

    Cell codes in ``grid`` (shape 48x78, uint8):
        0 = unexplored (black)
        1 = ocean
        2 = land
        3 = city / unit marker
        4 = white viewport border
    """
    grid: Any  # np.ndarray shape (48, 78), dtype uint8
    viewport_box: Optional[Tuple[int, int, int, int]]  # (x0, y0, x1, y1) inside minimap
    explored_pixels: int
    land_pixels: int
    ocean_pixels: int
    city_pixels: int


@dataclass(frozen=True)
class CityScreenReading:
    name: str
    population_people: Optional[int]
    size: Optional[int]
    buildings: Tuple[str, ...] = ()


@dataclass(frozen=True)
class TileSummary:
    col: int
    row: int
    explored: bool
    is_ocean: bool
    is_city: bool = False
    has_hut: bool = False


@dataclass(frozen=True)
class VisionObservation:
    screen: ScreenKind
    captured_at: float
    panel: Optional[PanelReading] = None
    minimap: Optional[MinimapReading] = None
    city_screen: Optional[CityScreenReading] = None
    visible_tiles: Tuple[TileSummary, ...] = ()
    menu_title: Optional[str] = None
    menu_items: Tuple[str, ...] = ()
    details: dict[str, Any] = field(default_factory=dict)
