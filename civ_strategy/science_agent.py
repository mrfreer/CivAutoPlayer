"""100% pure-Python Science / Spaceship strategic planner for Civilization I.

Architectural invariants (enforced by test_architecture_boundaries.py):
- Zero imports of ``gamestate``, ``terrain``, ``winio``, ``ocr``, ``PIL``, or ``civbot``.
- Zero Civ II buildings, wonders, or technologies.
- Every decision function returns ``(choice, reason)`` deterministically.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Iterable, Optional, Sequence, Tuple

from civ_strategy.civ1_rules import (
    CIV1_BUILDINGS,
    CIV1_SPACESHIP_PARTS,
    CIV1_WONDERS,
    GOVERNMENT_ORDER_SCIENCE,
    SCIENCE_TECH_ORDER,
)

# Numpad direction keys matching Civ I DOS
DIR_TO_KEY = {
    (-1, -1): "kp7", (0, -1): "kp8", (1, -1): "kp9",
    (-1, 0): "kp4",                   (1, 0): "kp6",
    (-1, 1): "kp1",  (0, 1): "kp2",  (1, 1): "kp3",
}

DEFENDER_ORDER = ("Mech. Inf.", "Riflemen", "Musketeers", "Phalanx", "Militia")
ATTACKER_ORDER = ("Armor", "Artillery", "Cannon", "Knights", "Chariot", "Catapult", "Cavalry", "Legion")
GOOD_CITY_TERRAIN = {"Grassland", "Plains", "River", "Hills"}
IRRIGABLE_TERRAIN = {"Grassland", "Plains", "River", "Desert"}
ROADABLE_TERRAIN = {"Grassland", "Plains", "Desert", "River", "Hills"}
NAVAL_UNITS = {"Trireme", "Sail", "Frigate", "Ironclad", "Cruiser", "Transport", "Battleship", "Carrier", "Submarine"}

# Authentic Civ I Science/Economy Wonder priority (zero Civ II items)
SCIENCE_WONDER_ORDER = (
    "Apollo Program",
    "Pyramids",
    "Colossus",
    "Copernicus' Observatory",
    "Isaac Newton's College",
    "SETI Program",
    "Darwin's Voyage",
    "Michelangelo's Chapel",
    "J.S. Bach's Cathedral",
    "Hoover Dam",
    "Great Library",
    "Women's Suffrage",
    "Hanging Gardens",
)


class EmpirePosture(str, Enum):
    FOUND_CAPITAL = "found_capital"
    EARLY_EXPANSION = "early_expansion"
    REPUBLIC_SCIENCE = "republic_science"
    SPACE_RACE = "space_race"


@dataclass
class ScienceAgentState:
    """Lightweight strategic memory across turns (pure Python, serializable)."""
    target_cities: int = 8
    cities_founded_est: int = 0
    settlers_built: int = 0
    defenders_built_by_city: dict[str, int] = field(default_factory=dict)
    spaceship_parts_built: dict[str, int] = field(default_factory=lambda: {
        "SS Structural": 0,
        "SS Component": 0,
        "SS Module": 0,
    })
    last_heading: Optional[Tuple[int, int]] = None
    turns_since_founding: int = 0
    blocked_dirs: set[Tuple[int, int]] = field(default_factory=set)


def determine_posture(
    *,
    num_cities: int,
    known_techs: Iterable[str] = (),
    production_options: Sequence[str] = (),
    target_cities: int = 8,
) -> EmpirePosture:
    if num_cities <= 0:
        return EmpirePosture.FOUND_CAPITAL
    techs = set(known_techs)
    opts = set(production_options)
    if (
        "Space Flight" in techs
        or "Apollo Program" in opts
        or bool(opts & set(CIV1_SPACESHIP_PARTS))
    ):
        return EmpirePosture.SPACE_RACE
    if num_cities < min(4, target_cities):
        return EmpirePosture.EARLY_EXPANSION
    return EmpirePosture.REPUBLIC_SCIENCE


def choose_research(
    options: Sequence[str],
    prereq_map: Optional[dict[str, list[str]]] = None,
) -> Tuple[str, str]:
    """Select the next advance on the authentic Civ I Science/Spaceship tech path."""
    if not options:
        raise ValueError("choose_research requires at least one legal option")

    opt_set = set(options)
    prereqs = prereq_map or {}

    def ancestors(tech: str) -> set[str]:
        seen: set[str] = set()
        stack = list(prereqs.get(tech, ()))
        while stack:
            cur = stack.pop()
            if cur not in seen:
                seen.add(cur)
                stack.extend(prereqs.get(cur, ()))
        return seen

    for goal in SCIENCE_TECH_ORDER:
        if goal in opt_set:
            return goal, f"science_path_direct:{goal}"
        if prereqs:
            anc = ancestors(goal)
            for opt in options:
                if opt in anc:
                    return opt, f"science_path_prereq:{opt}->for:{goal}"

    return options[0], "science_path_fallback"


def choose_government(options: Sequence[str]) -> Tuple[Optional[str], str]:
    """Pick the strongest available government for Science/Spaceship play."""
    opt_set = set(options)
    for gov in GOVERNMENT_ORDER_SCIENCE:
        if gov in opt_set:
            return gov, f"science_gov:{gov}"
    return (options[0], "gov_fallback") if options else (None, "no_gov_options")


def choose_rate_adjustment(
    *,
    gold: Optional[int],
    tax_rate: Optional[int],
    lux_rate: Optional[int],
    science_rate: Optional[int],
    num_cities: int = 1,
    has_disorder: bool = False,
) -> Tuple[Optional[Tuple[str, int]], str]:
    """Dynamic rate controller that avoids the legacy tax-rate ratchet bug.

    Returns ``((rate_kind, target_pct), reason)`` where ``rate_kind`` is
    ``'tax'`` or ``'lux'``, or ``(None, reason)`` if rates are already optimal.
    """
    if None in (gold, tax_rate, lux_rate, science_rate):
        return None, "rates_unobserved"

    if has_disorder and lux_rate < 40:
        return ("lux", min(40, lux_rate + 10)), "disorder_raise_lux"

    low_floor = max(20, 8 * max(1, num_cities))
    high_reserve = max(80, 25 * max(1, num_cities))

    if gold < low_floor and tax_rate < 50:
        return ("tax", min(50, tax_rate + 10)), "low_treasury_raise_tax"

    # Key fix vs legacy civbot.py: actively lower tax back down to fuel science!
    if gold >= high_reserve and tax_rate > 10:
        return ("tax", max(10, tax_rate - 10)), "healthy_treasury_boost_science"

    if not has_disorder and lux_rate > 0 and gold >= low_floor:
        return ("lux", max(0, lux_rate - 10)), "calm_empire_lower_lux"

    return None, "rates_balanced"


def _best_available(preferred: Sequence[str], options: Sequence[str]) -> Optional[str]:
    opt_set = set(options)
    for item in preferred:
        if item in opt_set:
            return item
    return None


def choose_production(
    city_name: str,
    options: Sequence[str],
    *,
    city_size: int = 2,
    num_cities: int = 1,
    is_capital: bool = False,
    in_disorder: bool = False,
    known_techs: Iterable[str] = (),
    state: Optional[ScienceAgentState] = None,
) -> Tuple[str, str]:
    """Unified, Science-first production selector using authentic 1991 Civ I items."""
    if not options:
        raise ValueError("choose_production requires at least one legal option")

    st = state or ScienceAgentState()
    posture = determine_posture(
        num_cities=num_cities,
        known_techs=known_techs,
        production_options=options,
        target_cities=st.target_cities,
    )
    opt_set = set(options)
    best_def = _best_available(DEFENDER_ORDER, options)
    city_defs = st.defenders_built_by_city.get(city_name, 0)

    # 1. Immediate happiness relief
    if in_disorder:
        for relief in ("Temple", "Cathedral", "Colosseum"):
            if relief in opt_set:
                return relief, "riot_relief"

    # 2. Minimum city garrison (every city gets at least 1 defender first)
    if city_defs < 1 and best_def:
        return best_def, "initial_city_garrison"

    # 3. Space Race Closure (highest strategic priority once Space Flight arrives)
    if posture == EmpirePosture.SPACE_RACE:
        if "Apollo Program" in opt_set:
            return "Apollo Program", "space_race_apollo"
        # Minimal valid Civ I spaceship: 15 Structural, 2 Component, 3 Module
        parts = st.spaceship_parts_built
        if parts.get("SS Module", 0) < 3 and "SS Module" in opt_set:
            return "SS Module", "space_race_module"
        if parts.get("SS Component", 0) < 2 and "SS Component" in opt_set:
            return "SS Component", "space_race_component"
        if parts.get("SS Structural", 0) < 15 and "SS Structural" in opt_set:
            return "SS Structural", "space_race_structural"

    # 4. Early expansion: grow to target_cities (never starve size-1 cities)
    if (
        "Settlers" in opt_set
        and city_size >= 2
        and num_cities < st.target_cities
        and (posture == EmpirePosture.EARLY_EXPANSION or st.settlers_built < st.target_cities + 2)
    ):
        # Capital builds a Temple/Library/second guard interspersed with expansion
        if not (is_capital and city_size >= 4 and "Library" in opt_set):
            return "Settlers", "science_empire_expansion"

    # 5. Core Science & Economy multipliers (authentic Civ I buildings only)
    science_infra = [
        "Library",
        "Temple",
        "Granary",
        "MarketPlace",
        "University",
        "Aqueduct",
        "Bank",
        "Factory",
        "Power Plant",
        "Hydro Plant",
        "Mfg. Plant",
        "Cathedral",
        "Barracks",      # Un-banned! Veteran units + healing
        "City Walls",
        "Courthouse",
        "Recycling Center",
        "Mass Transit",
        "Colosseum",
    ]
    # Prioritize Aqueduct when city nears the Civ I size-10 cap
    if city_size >= 8 and "Aqueduct" in opt_set:
        return "Aqueduct", "city_size_cap_aqueduct"
    # Prioritize Temple when growing under Monarchy/Republic
    if city_size >= 3 and "Temple" in opt_set:
        return "Temple", "growth_happiness_temple"

    # 6. High-value Science/Empire Wonders in developed cities
    if city_size >= 4 and num_cities >= 3:
        wonder = _best_available(SCIENCE_WONDER_ORDER, options)
        if wonder and (is_capital or wonder in ("Apollo Program", "SETI Program", "Hoover Dam", "Darwin's Voyage")):
            return wonder, f"science_wonder:{wonder}"

    infra = _best_available(science_infra, options)
    if infra:
        return infra, f"science_infrastructure:{infra}"

    # 7. Secondary garrison / veteran defender / worker Settler fallback
    if city_defs < 2 and best_def:
        return best_def, "second_city_garrison"
    if "Settlers" in opt_set and city_size >= 2:
        return "Settlers", "worker_settler_fallback"
    if best_def:
        return best_def, "defender_fallback"

    # Never choose Palace unless forced
    for opt in options:
        if opt != "Palace":
            return opt, "generic_available_fallback"
    return options[0], "only_option_fallback"


def choose_unit_action(
    *,
    unit_type: str,
    terrain: Optional[str],
    improvements: Sequence[str] = (),
    home_city: Optional[str] = None,
    num_cities: int = 0,
    visible_tiles: Sequence[object] = (),
    unit_col: int = 7,
    unit_row: int = 6,
    known_techs: Iterable[str] = (),
    state: Optional[ScienceAgentState] = None,
) -> Tuple[str, str]:
    """Choose a single Civ I key command for the active unit from pure vision."""
    st = state or ScienceAgentState()
    tile_map = {(t.col, t.row): t for t in visible_tiles}
    here = tile_map.get((unit_col, unit_row))
    imp_set = set(improvements)
    techs = set(known_techs)

    visible_cities = [(t.col, t.row) for t in visible_tiles if getattr(t, "is_city", False)]
    visible_huts = [(t.col, t.row) for t in visible_tiles if getattr(t, "has_hut", False)]

    def chebyshev(a: Tuple[int, int], b: Tuple[int, int]) -> int:
        return max(abs(a[0] - b[0]), abs(a[1] - b[1]))

    nearest_city_dist = (
        min(chebyshev((unit_col, unit_row), c) for c in visible_cities)
        if visible_cities
        else 99
    )

    def step_toward(target: Tuple[int, int], *, allow_ocean: bool = False) -> Optional[Tuple[str, Tuple[int, int]]]:
        best = None
        for (dx, dy), key in DIR_TO_KEY.items():
            if (dx, dy) in st.blocked_dirs:
                continue
            nc, nr = unit_col + dx, unit_row + dy
            t = tile_map.get((nc, nr))
            if t is None:
                continue
            if allow_ocean:
                if t.explored and not t.is_ocean and not t.is_city:
                    continue
            else:
                if t.explored and t.is_ocean:
                    continue
            d = chebyshev((nc, nr), target)
            if best is None or d < best[0]:
                best = (d, key, (dx, dy))
        return (best[1], best[2]) if best is not None else None

    def explore_step(*, allow_ocean: bool = False) -> Tuple[str, str]:
        # 1. Step toward any visible tribal hut (land units)
        if not allow_ocean and visible_huts:
            hut = min(visible_huts, key=lambda h: chebyshev((unit_col, unit_row), h))
            moved = step_toward(hut, allow_ocean=False)
            if moved:
                st.last_heading = moved[1]
                return moved[0], f"pursue_hut:{hut}"

        # 2. Score each adjacent passable direction by nearby unexplored tiles + heading momentum
        best_score = -1e9
        best_move = None
        for (dx, dy), key in DIR_TO_KEY.items():
            if (dx, dy) in st.blocked_dirs:
                continue
            nc, nr = unit_col + dx, unit_row + dy
            t = tile_map.get((nc, nr))
            if t is None:
                continue
            if allow_ocean:
                if t.explored and not t.is_ocean:
                    continue
            else:
                if t.explored and t.is_ocean:
                    continue
            # Count unexplored tiles within radius 2 of candidate destination
            unexplored_near = 0
            for rr in range(nr - 2, nr + 3):
                for cc in range(nc - 2, nc + 3):
                    nt = tile_map.get((cc, rr))
                    if nt is not None and not nt.explored:
                        unexplored_near += 1
            momentum = 1.5 if st.last_heading == (dx, dy) else 0.0
            score = unexplored_near + momentum
            if score > best_score:
                best_score = score
                best_move = (key, (dx, dy))
        if best_move is not None:
            st.last_heading = best_move[1]
            return best_move[0], "explore_frontier"
        return "space", "no_passable_move"

    # --- SETTLERS ---
    if unit_type == "Settlers":
        # Capital founding: found immediately on good terrain, or after 2 steps
        if num_cities == 0:
            if terrain in GOOD_CITY_TERRAIN or terrain is None or st.turns_since_founding >= 2:
                st.turns_since_founding = 0
                return "b", "found_capital"
            st.turns_since_founding += 1
            return explore_step(allow_ocean=False)

        # Expansion city founding: >= 4 tiles from any visible city on good land
        if num_cities < st.target_cities and nearest_city_dist >= 4 and terrain in GOOD_CITY_TERRAIN:
            return "b", "found_expansion_city"

        # Infrastructure near cities: Roads -> Railroads -> Irrigation -> Mines
        if nearest_city_dist <= 2 and here is not None and not here.is_city:
            if "Road" not in imp_set and terrain in ROADABLE_TERRAIN:
                return "r", "build_road"
            if "Railroad" in techs and "Railroad" not in imp_set and "Road" in imp_set:
                return "r", "upgrade_railroad"
            if "Irrigation" not in imp_set and terrain in IRRIGABLE_TERRAIN:
                return "i", "build_irrigation"
            if "Mine" not in imp_set and terrain == "Hills":
                return "m", "build_hill_mine"

        # Otherwise head away from nearest city to find a 4-tile site or unexplored land
        if visible_cities and num_cities < st.target_cities:
            nearest = min(visible_cities, key=lambda c: chebyshev((unit_col, unit_row), c))
            # Pick passable land step maximizing distance from nearest city
            best_far = None
            for (dx, dy), key in DIR_TO_KEY.items():
                if (dx, dy) in st.blocked_dirs:
                    continue
                nc, nr = unit_col + dx, unit_row + dy
                t = tile_map.get((nc, nr))
                if t is None or (t.explored and t.is_ocean) or t.is_city:
                    continue
                d = chebyshev((nc, nr), nearest)
                if best_far is None or d > best_far[0]:
                    best_far = (d, key, (dx, dy))
            if best_far is not None:
                st.last_heading = best_far[2]
                return best_far[1], "settler_seek_city_site"

        return explore_step(allow_ocean=False)

    # --- NAVAL UNITS ---
    if unit_type in NAVAL_UNITS:
        return explore_step(allow_ocean=True)

    # --- DEFENDERS ---
    if unit_type in DEFENDER_ORDER:
        # Fortify when standing inside a city tile
        if here is not None and here.is_city:
            return "f", "fortify_city_garrison"
        return explore_step(allow_ocean=False)

    # --- CARAVAN / DIPLOMAT / AIR ---
    if unit_type in ("Caravan", "Diplomat", "Fighter", "Bomber", "Nuclear"):
        return "s", "sentry_specialist"

    # --- ATTACKERS / SCOUTS ---
    return explore_step(allow_ocean=False)
