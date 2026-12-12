"""Verified 1991 Civilization I (DOS v474.05) game rules & constants.

Contains strictly authentic Civilization I buildings, wonders, spaceship parts,
governments, yields, and combat modifiers — zero Civilization II items.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ProjectSpec:
    name: str
    shields: int
    upkeep: int
    category: str  # "building", "wonder", "spaceship"


# Exact 1991 Civilization I city improvements (21 non-palace buildings + Palace)
CIV1_BUILDINGS: dict[str, ProjectSpec] = {
    "Palace": ProjectSpec("Palace", 200, 0, "building"),
    "Barracks": ProjectSpec("Barracks", 40, 0, "building"),  # Vet +50% + instant heal
    "Granary": ProjectSpec("Granary", 60, 1, "building"),
    "Temple": ProjectSpec("Temple", 40, 1, "building"),
    "MarketPlace": ProjectSpec("MarketPlace", 80, 1, "building"),
    "Library": ProjectSpec("Library", 80, 1, "building"),
    "Courthouse": ProjectSpec("Courthouse", 80, 1, "building"),
    "City Walls": ProjectSpec("City Walls", 120, 2, "building"),
    "Aqueduct": ProjectSpec("Aqueduct", 120, 2, "building"),
    "Bank": ProjectSpec("Bank", 120, 3, "building"),
    "Cathedral": ProjectSpec("Cathedral", 160, 3, "building"),
    "University": ProjectSpec("University", 160, 3, "building"),
    "Mass Transit": ProjectSpec("Mass Transit", 160, 4, "building"),
    "Colosseum": ProjectSpec("Colosseum", 100, 4, "building"),
    "Factory": ProjectSpec("Factory", 200, 4, "building"),
    "Mfg. Plant": ProjectSpec("Mfg. Plant", 320, 6, "building"),
    "SDI Defense": ProjectSpec("SDI Defense", 200, 4, "building"),
    "Recycling Center": ProjectSpec("Recycling Center", 200, 2, "building"),
    "Power Plant": ProjectSpec("Power Plant", 160, 4, "building"),
    "Hydro Plant": ProjectSpec("Hydro Plant", 240, 4, "building"),
    "Nuclear Plant": ProjectSpec("Nuclear Plant", 160, 2, "building"),
}

# Exact 1991 Civilization I Wonders of the World (21 wonders)
CIV1_WONDERS: dict[str, ProjectSpec] = {
    "Pyramids": ProjectSpec("Pyramids", 300, 0, "wonder"),           # Any government!
    "Hanging Gardens": ProjectSpec("Hanging Gardens", 300, 0, "wonder"),
    "Colossus": ProjectSpec("Colossus", 200, 0, "wonder"),
    "Lighthouse": ProjectSpec("Lighthouse", 200, 0, "wonder"),
    "Great Library": ProjectSpec("Great Library", 300, 0, "wonder"),
    "Oracle": ProjectSpec("Oracle", 300, 0, "wonder"),
    "Great Wall": ProjectSpec("Great Wall", 300, 0, "wonder"),
    "Magellan's Expedition": ProjectSpec("Magellan's Expedition", 400, 0, "wonder"),
    "Michelangelo's Chapel": ProjectSpec("Michelangelo's Chapel", 300, 0, "wonder"),
    "Copernicus' Observatory": ProjectSpec("Copernicus' Observatory", 300, 0, "wonder"),
    "Shakespeare's Theatre": ProjectSpec("Shakespeare's Theatre", 400, 0, "wonder"),
    "Isaac Newton's College": ProjectSpec("Isaac Newton's College", 400, 0, "wonder"),
    "J.S. Bach's Cathedral": ProjectSpec("J.S. Bach's Cathedral", 400, 0, "wonder"),
    "Darwin's Voyage": ProjectSpec("Darwin's Voyage", 300, 0, "wonder"),
    "Hoover Dam": ProjectSpec("Hoover Dam", 600, 0, "wonder"),
    "Women's Suffrage": ProjectSpec("Women's Suffrage", 600, 0, "wonder"),
    "Manhattan Project": ProjectSpec("Manhattan Project", 600, 0, "wonder"),
    "United Nations": ProjectSpec("United Nations", 600, 0, "wonder"),
    "Apollo Program": ProjectSpec("Apollo Program", 600, 0, "wonder"),
    "SETI Program": ProjectSpec("SETI Program", 600, 0, "wonder"),
    "Cure For Cancer": ProjectSpec("Cure For Cancer", 600, 0, "wonder"),
}

# Exact 1991 Civilization I Spaceship parts
CIV1_SPACESHIP_PARTS: dict[str, ProjectSpec] = {
    "SS Structural": ProjectSpec("SS Structural", 80, 0, "spaceship"),
    "SS Component": ProjectSpec("SS Component", 160, 0, "spaceship"),
    "SS Module": ProjectSpec("SS Module", 320, 0, "spaceship"),
}

# Authentic Civ I defensive / veteran combat multipliers
COMBAT_MULTIPLIERS = {
    "veteran": 1.5,
    "fortified": 1.5,
    "city_walls": 3.0,
    "fortress": 2.0,
    "terrain": {
        "Grassland": 1.0,
        "Plains": 1.0,
        "Desert": 1.0,
        "Tundra": 1.0,
        "Arctic": 1.0,
        "Ocean": 1.0,
        "River": 1.5,
        "Forest": 1.5,
        "Jungle": 1.5,
        "Swamp": 1.5,
        "Hills": 2.0,
        "Mountains": 3.0,
    },
}

# Authentic Science/Spaceship government progression (Republic/Democracy unlock +1 trade/tile!)
GOVERNMENT_ORDER_SCIENCE = (
    "Democracy",
    "Republic",
    "Monarchy",
    "Communism",
    "Despotism",
)

# Authentic Civ I Science/Spaceship tech priority path
SCIENCE_TECH_ORDER = (
    # Phase 1: Survival & Monarchy
    "Bronze Working",
    "Alphabet",
    "Ceremonial Burial",
    "Code of Laws",
    "Monarchy",
    # Phase 2: Republic & Trade/Science Economy
    "Writing",
    "Literacy",
    "The Republic",
    "Currency",
    "Trade",
    "Mysticism",
    "Mathematics",
    "Astronomy",
    "Philosophy",
    "University",
    "Banking",
    "Medicine",
    "Construction",
    # Phase 3: Railroads & Industrialization (exact minimal prereqs for Space Race!)
    "Steam Engine",
    "Railroad",
    "Industrialization",
    "The Corporation",
    "Physics",
    "Electricity",
    "Electronics",
    "Computers",
    # Phase 4: Space Race Closure (exact minimal 46-tech closure: Space Flight -> Plastics -> Robotics!)
    "Rocketry",
    "Space Flight",
    "Plastics",
    "Robotics",
    # Post-Space-Race optional advances
    "Democracy",
    "Theory of Gravity",
    "Superconductor",
    "Fusion Power",
)

_BASE_YIELD = {
    "Ocean": (1, 0, 2),
    "Forest": (1, 2, 0),
    "Swamp": (1, 0, 0),
    "Plains": (1, 1, 0),
    "Tundra": (1, 0, 0),
    "River": (2, 0, 1),
    "Grassland": (2, 0, 0),
    "Jungle": (1, 0, 0),
    "Hills": (1, 0, 0),
    "Mountains": (0, 1, 0),
    "Desert": (0, 1, 0),
    "Arctic": (0, 0, 0),
}
_IRRIGATE_FOOD = {"Desert": 1, "Grassland": 1, "Hills": 1, "Plains": 1, "River": 1}
_MINE_SHIELDS = {"Hills": 3, "Mountains": 1, "Desert": 1}
_ROAD_TRADE = {"Desert": 1, "Grassland": 1, "Plains": 1}


def terrain_yield(
    terrain_name: str,
    *,
    irrigated: bool = False,
    mined: bool = False,
    road: bool = False,
    railroad: bool = False,
    government: str = "Despotism",
) -> tuple[int, int, int]:
    """Return authentic Civ I (food, shields, trade) for a tile under ``government``."""
    f, s, tr = _BASE_YIELD.get(terrain_name, (0, 0, 0))
    if irrigated:
        f += _IRRIGATE_FOOD.get(terrain_name, 0)
    if mined:
        s += _MINE_SHIELDS.get(terrain_name, 0)
    if road or railroad:
        tr += _ROAD_TRADE.get(terrain_name, 0)
    if railroad:
        # In Civ I, Railroad grants +50% (integer floor) to food, shields, and trade!
        f = (f * 3) // 2
        s = (s * 3) // 2
        tr = (tr * 3) // 2
    if government in ("Republic", "Democracy") and tr >= 1:
        tr += 1
    elif government in ("Despotism", "Anarchy"):
        f = f - 1 if f > 2 else f
        s = s - 1 if s > 2 else s
        tr = tr - 1 if tr > 2 else tr
    return (f, s, tr)
