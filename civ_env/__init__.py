"""Pure-vision Civilization I (DOS 474.05) environment layer.

Architectural invariant (enforced by test_architecture_boundaries.py):
No module in ``civ_env`` may ever import ``gamestate`` or ``terrain`` or read
DOSBox process memory. All perception is strictly from 320x200 VGA frames.
"""
from civ_env.types import (
    ActionResult,
    ActionStatus,
    ActiveUnitReading,
    CityScreenReading,
    MinimapReading,
    PanelReading,
    ScreenKind,
    TileSummary,
    VisionObservation,
)
from civ_env.minimap import decode_minimap, register_minimap
from civ_env.panel import decode_panel, normalize_frame
from civ_env.city_screen import decode_city_screen, pop_to_city_size
from civ_env.screen import classify_screen, observe_frame
from civ_env.tiles import locate_blinking_unit, scan_viewport_tiles
from civ_env.turbo import build_dosbox_config
from civ_env.controller import ControllerStop, VisionController

__all__ = [
    "ActionResult",
    "ActionStatus",
    "ActiveUnitReading",
    "CityScreenReading",
    "ControllerStop",
    "MinimapReading",
    "PanelReading",
    "ScreenKind",
    "TileSummary",
    "VisionController",
    "VisionObservation",
    "decode_minimap",
    "register_minimap",
    "decode_panel",
    "normalize_frame",
    "decode_city_screen",
    "pop_to_city_size",
    "classify_screen",
    "observe_frame",
    "locate_blinking_unit",
    "scan_viewport_tiles",
    "build_dosbox_config",
]
