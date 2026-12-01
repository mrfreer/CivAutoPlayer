"""Pure-Python Civilization I strategic engine (Science/Spaceship first).

Architectural invariant: zero imports of ``gamestate``, ``terrain``, ``winio``,
``ocr``, or ``PIL``. All strategic logic is deterministic and unit-testable in
milliseconds.
"""
from civ_strategy.civ1_rules import (
    CIV1_BUILDINGS,
    CIV1_WONDERS,
    CIV1_SPACESHIP_PARTS,
    COMBAT_MULTIPLIERS,
    GOVERNMENT_ORDER_SCIENCE,
    SCIENCE_TECH_ORDER,
    terrain_yield,
)

__all__ = [
    "CIV1_BUILDINGS",
    "CIV1_WONDERS",
    "CIV1_SPACESHIP_PARTS",
    "COMBAT_MULTIPLIERS",
    "GOVERNMENT_ORDER_SCIENCE",
    "SCIENCE_TECH_ORDER",
    "terrain_yield",
]
