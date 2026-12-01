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
from civ_strategy.science_agent import (
    EmpirePosture,
    ScienceAgentState,
    choose_government,
    choose_production,
    choose_rate_adjustment,
    choose_research,
    choose_unit_action,
    determine_posture,
)

__all__ = [
    "CIV1_BUILDINGS",
    "CIV1_WONDERS",
    "CIV1_SPACESHIP_PARTS",
    "COMBAT_MULTIPLIERS",
    "EmpirePosture",
    "GOVERNMENT_ORDER_SCIENCE",
    "SCIENCE_TECH_ORDER",
    "ScienceAgentState",
    "choose_government",
    "choose_production",
    "choose_rate_adjustment",
    "choose_research",
    "choose_unit_action",
    "determine_posture",
    "terrain_yield",
]
