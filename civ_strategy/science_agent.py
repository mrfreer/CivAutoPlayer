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

# Authentic Civ I Science/Economy Wonder priority (zero Civ II items, 0g/turn maintenance!)
SCIENCE_WONDER_ORDER = (
    "Apollo Program",
    "SETI Program",
    "J.S. Bach's Cathedral",
    "Copernicus' Observatory",
    "Isaac Newton's College",
    "Darwin's Voyage",
    "Hoover Dam",
    "Women's Suffrage",
    "Michelangelo's Chapel",
    "Cure For Cancer",
    "Colossus",
    "Pyramids",
    "Great Library",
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
    modern_defenders_built_by_city: dict[str, int] = field(default_factory=dict)
    unit_order_started_turn: dict[str, int] = field(default_factory=dict)
    spaceship_parts_built: dict[str, int] = field(default_factory=lambda: {
        "SS Structural": 0,
        "SS Component": 0,
        "SS Module": 0,
    })
    last_heading: Optional[Tuple[int, int]] = None
    turns_since_founding: int = 0
    blocked_dirs: set[Tuple[int, int]] = field(default_factory=set)
    blocked_orders: set[str] = field(default_factory=set)
    spaceship_launched: bool = False
    spaceship_arrival_year: Optional[int] = None
    structural_target: int = 12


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


def choose_government(
    options: Sequence[str],
    *,
    num_cities: int = 4,
    turn: int = 250,
    has_disorder: bool = False,
    temples_pending: bool = False,
) -> Tuple[Optional[str], str]:
    """Pick the strongest available government for Science/Spaceship play.

    Stay in Monarchy while still expanding (<4 cities before Turn 120), then
    immediately graduate to Republic once 4+ cities are founded so we capture
    100+ BC turns of Republic +1 Trade/tile before 1 AD tech costs double!
    """
    opt_set = set(options)
    if num_cities < 5 and turn < 120 and "Monarchy" in opt_set:
        return "Monarchy", "science_gov:Monarchy_expansion"
    for gov in GOVERNMENT_ORDER_SCIENCE:
        if gov == "Democracy" and has_disorder and "Republic" in opt_set:
            continue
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
    space_techs_complete: bool = False,
    apollo_in_progress: bool = False,
) -> Tuple[Optional[Tuple[str, int]], str]:
    """Dynamic rate controller that avoids the legacy tax-rate ratchet bug.

    Returns ``((rate_kind, target_pct), reason)`` where ``rate_kind`` is
    ``'tax'`` or ``'lux'``, or ``(None, reason)`` if rates are already optimal.
    """
    if None in (gold, tax_rate, lux_rate, science_rate):
        return None, "rates_unobserved"

    # Allow up to 30% Luxuries normally (40% during Space-Race Gold Rush when 0% Science
    # is needed) so large Republic cities NEVER stay frozen in 150-turn Civil Disorder!
    # In Civ I, lux + tax cannot exceed 100%, so lower tax first if needed.
    max_lux = 40 if space_techs_complete else 30
    if has_disorder and lux_rate < max_lux:
        want_lux = min(max_lux, lux_rate + 10)
        if tax_rate + want_lux > 100:
            return ("tax", max(0, 100 - want_lux)), "make_room_for_disorder_lux"
        return ("lux", want_lux), "disorder_raise_lux"

    # Space-Race Gold Rush: once Space Flight + Plastics + Robotics are ALL known,
    # zero more techs are needed — drop idle Luxury and jump Tax straight to 80%
    # (leaving 20% headroom for instant disorder relief) to Rush-Buy Apollo & SS parts!
    if space_techs_complete:
        if not has_disorder and lux_rate > 0:
            return ("lux", max(0, lux_rate - 10)), "space_race_drop_idle_lux"
        want_tax = min(80, max(50, 100 - lux_rate))
        if tax_rate < want_tax:
            return ("tax", want_tax), "space_race_gold_rush"
        return None, "space_race_gold_maxed"

    # While Apollo Program is already under construction (and Plastics/Robotics still
    # researching), build a gold war chest at 40% tax so we can Rush-Buy Apollo!
    if apollo_in_progress and (gold or 0) < 1200:
        if tax_rate < 40:
            return ("tax", min(40, tax_rate + 10)), "apollo_rush_fund"
        return None, "apollo_rush_fund_hold"

    # Keep Science at 70-90% during the tech race while maintaining a safe treasury
    # floor (30-60g). If gold drops below 30g (imminent bankruptcy auto-sell!), allow
    # emergency tax up to 70% (minus lux) so Civ I NEVER destroys a Library/University/Temple!
    low_floor = max(30, 10 * max(1, num_cities))
    high_reserve = max(90, 26 * max(1, num_cities))
    if gold < 30:
        max_emergency_tax = max(30, min(70, 80 - lux_rate))
    else:
        max_emergency_tax = max(30, min(50, 70 - lux_rate))

    if gold < low_floor and tax_rate < max_emergency_tax:
        return ("tax", min(max_emergency_tax, tax_rate + 10)), "low_treasury_raise_tax"

    # Key fix vs legacy civbot.py: actively lower tax back down to fuel science!
    if (gold >= high_reserve or tax_rate > max_emergency_tax) and tax_rate > 10:
        return ("tax", max(10, tax_rate - 10)), "healthy_treasury_boost_science"

    if not has_disorder and lux_rate > 0:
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
    turn: int = 0,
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
    techs = set(known_techs)
    best_def = _best_available(DEFENDER_ORDER, options)
    best_modern_def = _best_available(("Mech. Inf.", "Riflemen", "Musketeers"), options)
    city_key = city_name.strip().title()
    city_defs = st.defenders_built_by_city.get(city_key, st.defenders_built_by_city.get(city_name, 0))
    modern_defs = st.modern_defenders_built_by_city.get(
        city_key, st.modern_defenders_built_by_city.get(city_name, 0)
    )

    # 1. Immediate happiness relief (during Space Race, only build cheap Temple, never 160s Cathedral ahead of Apollo/SS!)
    if in_disorder:
        relief_opts = ("Temple",) if posture == EmpirePosture.SPACE_RACE else ("Temple", "Cathedral", "Colosseum")
        for relief in relief_opts:
            if relief in opt_set:
                return relief, "riot_relief"

    # 2. Minimum initial city garrison (1 defender per city — avoids Republic -1 shield/unit bloat;
    # skipped for mature cities during active Space Race so checkpoints never build extra units!)
    if city_defs < 1 and best_def and not (posture == EmpirePosture.SPACE_RACE and not st.spaceship_launched and city_size >= 4):
        return best_def, "initial_city_garrison"

    # 3. Space Race Closure (HIGHEST strategic priority once Space Flight arrives, until launched!
    # MUST run BEFORE modern_fortress_garrison / City Walls so a 500-shield Wonder pre-build
    # transfers 100% into Apollo Program instead of getting destroyed by a 30-shield Riflemen!)
    if posture == EmpirePosture.SPACE_RACE and not st.spaceship_launched:
        if "Apollo Program" in opt_set:
            return "Apollo Program", "space_race_apollo"
        # Parallel minimal 100%-success Civ I spaceship (3 Modules + 2 Components + 12+ Structurals):
        # Live capture proved 10-12 SS Structurals connect 1 Habitation + 1 Life Support + 1 Solar
        # Panel + 1 Propulsion + 1 Fuel (100% Support, 100% Energy, 100% Fuel), with live HUD
        # auto-bumping structural_target if any subpart remains unconnected!
        # Interleave 2 Modules -> 2 Components -> 3rd Module so Fuel/Propulsion never wait 100
        # turns behind a slow 3rd Module!
        parts = st.spaceship_parts_built
        str_tgt = max(12, st.structural_target)
        if city_size < 6:
            if parts.get("SS Structural", 0) < str_tgt and "SS Structural" in opt_set:
                return "SS Structural", "space_race_structural_spine"
            if parts.get("SS Component", 0) < 2 and "SS Component" in opt_set:
                return "SS Component", "space_race_component"
            if parts.get("SS Module", 0) < 3 and "SS Module" in opt_set:
                return "SS Module", "space_race_module"
        else:
            if parts.get("SS Module", 0) < 2 and "SS Module" in opt_set:
                return "SS Module", "space_race_module"
            if parts.get("SS Component", 0) < 2 and "SS Component" in opt_set:
                return "SS Component", "space_race_component"
            if parts.get("SS Module", 0) < 3 and "SS Module" in opt_set:
                return "SS Module", "space_race_module"
            if parts.get("SS Structural", 0) < str_tgt and "SS Structural" in opt_set:
                return "SS Structural", "space_race_structural"
        if parts.get("SS Structural", 0) < max(str_tgt, 16) and "SS Structural" in opt_set:
            return "SS Structural", "space_race_structural_bonus"
        if parts.get("SS Component", 0) < 4 and "SS Component" in opt_set:
            return "SS Component", "space_race_component_bonus"
        if parts.get("SS Module", 0) < 4 and "SS Module" in opt_set:
            return "SS Module", "space_race_module_bonus"

    # 3b. Modern fortress survival (pre-Space-Race, or post-launch): 1 Musketeer, upgrading to
    # 2 Riflemen/Mech. Inf. once Conscription/Labor Union arrive (3 once spaceship is in flight!)
    # paired with City Walls so core cities never fall to late-game AI attacks.
    want_modern = 3 if st.spaceship_launched else (2 if ("Conscription" in techs or "Labor Union" in techs) else 1)
    if best_modern_def and modern_defs < want_modern:
        return best_modern_def, "modern_fortress_garrison"
    if (
        "City Walls" in opt_set
        and bool(techs & {"Gunpowder", "Conscription", "Labor Union"})
        and posture != EmpirePosture.SPACE_RACE
    ):
        return "City Walls", "fortress_city_walls"

    # 4. Early expansion: grow rapidly to 5 cities (sweet spot for Chieftain Science &
    # Spaceship production without Republic Settler shield drain!), keeping Settlers up to
    # Turn 130 (or Turn 165 if still <4 cities)!
    settler_turn_cap = 130 if num_cities >= 4 else 165
    if (
        "Settlers" in opt_set
        and city_size >= 2
        and num_cities < min(st.target_cities, 5)
        and st.settlers_built < 6
        and turn < settler_turn_cap
    ):
        # Always expand to at least 4 cities before pausing capital Settlers for Temple/Library
        if num_cities < 4 or not (is_capital and city_size >= 5 and ("Temple" in opt_set or "Library" in opt_set)):
            return "Settlers", "science_empire_expansion"

    # 5. Break-even Civ I Science & Economy multipliers:
    # Keep per-city upkeep ultra-lean (Temple 1g + Granary 1g + Library 1g + MarketPlace 1g = 4g/city!)
    # so Tax stays at 10-20%, Science stays at 80-90%, and treasury builds a 1,000g+ Apollo war chest!
    # Gate 3-4g/turn buildings strictly on break-even city sizes (University >=7, Bank >=8,
    # Cathedral >=8, Factory >=7 & late-game), and invest surplus shields in 0g/turn Wonders!
    science_infra = [
        "Temple",
        "Library",
        "MarketPlace",
        "Barracks",      # Un-banned! 0g/turn upkeep, veteran (+50%) defenders + instant heal
    ]
    # Always build Temple (40s, 1g) FIRST so NO city ever deadlocks in disorder!
    if "Temple" in opt_set:
        return "Temple", "growth_happiness_temple"
    # Granary (60s, 1g) in growing cities (size < 6) DOUBLES growth rate to reach size 7-9 fast!
    if city_size < 6 and "Granary" in opt_set:
        return "Granary", "growth_multiplier_granary"
    # Library (+50% science, 1g) and MarketPlace (+50% tax & lux, 1g): highest ROI in Civ I!
    if "Library" in opt_set:
        return "Library", "science_multiplier_library"
    if city_size >= 3 and "MarketPlace" in opt_set:
        return "MarketPlace", "economy_upkeep_marketplace"
    # 3g/turn buildings ONLY in large size 7-8+ cities where their multiplier exceeds upkeep!
    if city_size >= 7 and "University" in opt_set:
        return "University", "science_multiplier_university"
    if city_size >= 8 and "Bank" in opt_set:
        return "Bank", "economy_bank"
    if city_size >= 8 and "Cathedral" in opt_set:
        return "Cathedral", "metropolis_happiness_cathedral"
    if city_size >= 9 and not in_disorder and "Aqueduct" in opt_set:
        return "Aqueduct", "city_size_cap_aqueduct"
    # Factory (200s, 4g upkeep!) ONLY in size 8+ core cities after Bank & late-game so 4g/turn
    # upkeep never triggers mid-game bankruptcy & Temple auto-sell!
    if (
        city_size >= 8
        and "Factory" in opt_set
        and (len(techs) >= 42 or "Space Flight" in techs)
    ):
        return "Factory", "industrial_shields_factory"

    # 6. Zero-maintenance (0g/turn!) Science/Happiness Wonders — also act as 100%-transfer
    # shield pre-builds for Apollo Program when Space Flight arrives!
    if city_size >= 3 and num_cities >= 2:
        wonder = _best_available(SCIENCE_WONDER_ORDER, options)
        if wonder:
            return wonder, f"science_wonder:{wonder}"

    infra = _best_available(science_infra, options)
    if infra:
        return infra, f"science_infrastructure:{infra}"

    # 6b. Any remaining 0g/turn Wonder acts as a 100%-transfer shield bank for Apollo Program
    # and stops finished mega-cities from spamming 20+ Republic-draining units!
    if city_size >= 4 and num_cities >= 2:
        any_wonder = next((opt for opt in options if opt in CIV1_WONDERS), None)
        if any_wonder:
            return any_wonder, f"prebuild_wonder:{any_wonder}"

    # 7. Secondary garrison / veteran defender / early worker Settler fallback
    if city_defs < 2 and best_def:
        return best_def, "second_city_garrison"
    if "Settlers" in opt_set and city_size >= 2 and turn < 180:
        return "Settlers", "worker_settler_fallback"
    if best_def:
        return best_def, "defender_fallback"

    # Never choose Palace unless forced
    for opt in options:
        if opt != "Palace":
            return opt, "generic_available_fallback"
    return options[0], "only_option_fallback"


def should_switch_production(
    city_name: str,
    current_prod: Optional[str],
    *,
    city_size: int,
    num_cities: int,
    shields: Optional[int] = None,
    cost: Optional[int] = None,
    turn: int = 0,
    apollo_in_progress: bool = False,
    has_disorder: bool = False,
    known_techs: Iterable[str] = (),
    state: Optional[ScienceAgentState] = None,
) -> Tuple[bool, str]:
    """Decide from F1 City Status whether a city should switch off its current build.

    In Civ I, cities that finish a unit silently repeat that unit forever
    (e.g., churning Militia indefinitely). Switching via F1 breaks that loop
    without throwing away heavily invested Wonders or buildings.
    """
    if not current_prod:
        return False, "unknown_current_build"
    st = state or ScienceAgentState()
    techs = set(known_techs)

    # AUTHENTIC 1991 CIV I RULE: When a city finishes a building/wonder and the popup
    # is dismissed without clicking CHANGE, Civ I leaves the already-owned building in
    # the production slot and silently overflows shields past 100% forever (e.g. 114/40,
    # 951/60)! Immediately switch any city with shields >= cost so it advances cleanly!
    if shields is not None and cost and shields >= cost:
        return True, f"completed_overflow_switch:{current_prod}"

    # Preserve Apollo Program while in progress; for SS parts, rebalance if a city
    # is silently repeating an already-fulfilled part type (e.g. 4th SS Component at 0 shields)
    # while essential Modules/Components/Structurals are still missing!
    if current_prod == "Apollo Program":
        return False, "preserve_space_race"
    if current_prod in CIV1_SPACESHIP_PARTS:
        parts = st.spaceship_parts_built
        str_tgt = max(12, st.structural_target)
        need_mod = parts.get("SS Module", 0) < 3 and "Robotics" in techs
        need_cmp = parts.get("SS Component", 0) < 2 and "Plastics" in techs
        need_str = parts.get("SS Structural", 0) < str_tgt
        if current_prod == "SS Component" and parts.get("SS Component", 0) >= 2 and (shields or 0) <= 60 and (need_mod or need_str):
            return True, "rebalance_ss_parts:SS Component"
        if current_prod == "SS Module" and parts.get("SS Module", 0) >= 3 and (shields or 0) <= 120 and (need_cmp or need_str):
            return True, "rebalance_ss_parts:SS Module"
        if current_prod == "SS Structural" and parts.get("SS Structural", 0) >= str_tgt and (shields or 0) <= 30 and (need_mod or need_cmp):
            return True, "rebalance_ss_parts:SS Structural"
        return False, "preserve_space_race"

    # Space Race: IMMEDIATELY pivot non-space cities onto Apollo / SS parts —
    # EXCEPT if another city is ALREADY building Apollo Program (so SS parts aren't
    # unlocked yet!), or if our spaceship has already launched!
    if "Space Flight" in techs and not apollo_in_progress and not st.spaceship_launched:
        return True, "switch_to_space_race"

    # Never interrupt an almost-finished building/wonder (>40% invested)
    if (
        current_prod in (set(CIV1_BUILDINGS) | set(CIV1_WONDERS))
        and shields is not None
        and cost
        and shields * 10 >= cost * 4
    ):
        return False, "preserve_invested_project"

    # Endless defender repeat loop (ancient Militia/Phalanx AND modern Musketeers/Riflemen/Mech. Inf.!):
    # Civ I silently repeats the last completed unit forever unless F1 switches it.
    # Protect an intentionally ordered unit ONLY while it is still building its first copy
    # (never let a 3-turn Musketeers repeat 4 times during a 12-turn window and drain -12 shields/turn!).
    city_key = city_name.strip().title()
    ordered_turn = st.unit_order_started_turn.get(city_key, st.unit_order_started_turn.get(city_name))
    if current_prod in ("Militia", "Phalanx", "Legion"):
        if (
            current_prod == "Phalanx"
            and ordered_turn is not None
            and (turn - ordered_turn < 3 or (turn - ordered_turn < 7 and (shields or 0) >= 8))
        ):
            return False, "finish_ordered_phalanx"
        if num_cities < 4:
            if city_size >= 2:
                return True, f"break_unit_repeat:{current_prod}"
        else:
            has_garrison = (
                st.defenders_built_by_city.get(city_key, st.defenders_built_by_city.get(city_name, 0)) >= 1
                or city_size >= 2
                or turn >= 12
            )
            if has_garrison:
                return True, f"break_unit_repeat:{current_prod}"
    if current_prod in ("Musketeers", "Riflemen", "Mech. Inf."):
        if ordered_turn is not None and (
            turn - ordered_turn < 3 or (turn - ordered_turn < 8 and (shields or 0) >= 12)
        ):
            return False, "finish_ordered_modern_garrison"
        modern_built = st.modern_defenders_built_by_city.get(
            city_key, st.modern_defenders_built_by_city.get(city_name, 0)
        )
        want_modern = 3 if st.spaceship_launched else 1
        if modern_built >= want_modern or (modern_built >= 1 and (shields or 0) <= 10):
            return True, f"break_modern_unit_repeat:{current_prod}"

    # Rescue ANY city deadlocked in Civil Disorder at 0-15 shields (e.g. City Walls 0/120!) -> build Temple/Cathedral!
    if (
        has_disorder
        and current_prod not in ("Temple", "Cathedral", "Colosseum")
        and city_size >= 3
        and (shields or 0) <= 15
    ):
        return True, "break_disorder_zero_shield_stall"

    # Rescue a city stuck at 0 shields on Granary while empire still needs expansion!
    if current_prod == "Granary" and num_cities < 4 and city_size >= 2 and turn < 100 and (shields or 0) <= 10:
        return True, "switch_granary_to_expansion"

    # Stop endless Settlers: never stall a size-1 city on Settlers, and pivot to Temple/Library
    # once 5 cities exist or after Turn 130 (Turn 165 if <4 cities)!
    if current_prod == "Settlers":
        if city_size <= 1:
            return True, "stop_size1_settler_stall"
        if num_cities >= min(st.target_cities, 5) and (shields or 0) <= 25:
            return True, "expansion_target_reached"
        settler_turn_cap = 130 if num_cities >= 4 else 165
        if turn >= settler_turn_cap and (shields or 0) <= 25:
            return True, "pivot_settlers_to_science"

    return False, "keep_current_build"


def choose_unit_action(
    *,
    unit_type: str,
    terrain: Optional[str],
    improvements: Sequence[str] = (),
    home_city: Optional[str] = None,
    num_cities: int = 0,
    turn: int = 0,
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
            if (terrain in GOOD_CITY_TERRAIN or terrain is None or st.turns_since_founding >= 2) and "b" not in st.blocked_orders:
                st.turns_since_founding = 0
                return "b", "found_capital"
            st.turns_since_founding += 1
            return explore_step(allow_ocean=False)

        # Expansion city founding FIRST while below target_cities; once 4+ cities exist,
        # pivot leftover Settlers into Road/Irrigation workers by Turn 115 so cities grow to size 10+!
        settler_found_cap = 115 if num_cities >= 4 else 165
        if num_cities < min(st.target_cities, 6) and turn < settler_found_cap:
            can_found_here = (
                (nearest_city_dist >= 4 and (terrain in GOOD_CITY_TERRAIN or terrain == "Forest"))
                or (nearest_city_dist >= 3 and st.turns_since_founding >= 5 and terrain in GOOD_CITY_TERRAIN)
            )
            if can_found_here and (here is None or not here.is_city) and "b" not in st.blocked_orders:
                st.turns_since_founding = 0
                return "b", "found_expansion_city"
            st.turns_since_founding += 1
            if visible_cities:
                best_far = None
                for (dx, dy), key in DIR_TO_KEY.items():
                    if (dx, dy) in st.blocked_dirs:
                        continue
                    nc, nr = unit_col + dx, unit_row + dy
                    t = tile_map.get((nc, nr))
                    if t is None or (t.explored and t.is_ocean) or t.is_city:
                        continue
                    min_d = min(chebyshev((nc, nr), c) for c in visible_cities)
                    momentum = 0.5 if st.last_heading == (dx, dy) else 0.0
                    score = min_d + momentum
                    if best_far is None or score > best_far[0]:
                        best_far = (score, key, (dx, dy))
                if best_far is not None:
                    st.last_heading = best_far[2]
                    return best_far[1], "settler_seek_city_site"
            return explore_step(allow_ocean=False)

        # Once expansion target is reached, improve infrastructure near cities:
        # Roads -> Railroads -> Irrigation -> Mines!
        # In Civ I Republic, Road (+1 trade) unlocks the Republic +1 trade bonus (0 -> 2 trade/tile!),
        # and Irrigation + Railroad double city growth & commerce!
        can_road_here = (
            terrain in ROADABLE_TERRAIN
            and (terrain != "River" or "Bridge Building" in techs)
        )
        if nearest_city_dist <= 2 and here is not None and not here.is_city:
            if "Road" not in imp_set and can_road_here and "r" not in st.blocked_orders:
                return "r", "build_road"
            if "Railroad" in techs and "Railroad" not in imp_set and "Road" in imp_set and "r" not in st.blocked_orders:
                return "r", "upgrade_railroad"
            if "Irrigation" not in imp_set and terrain in IRRIGABLE_TERRAIN and "i" not in st.blocked_orders:
                return "i", "build_irrigation"
            if "Mine" not in imp_set and terrain == "Hills" and "m" not in st.blocked_orders:
                return "m", "build_hill_mine"

        # Free late-game Republic food/shield upkeep once core road/irrigation network is built (Turn 245+)
        if turn >= 245:
            if here is not None and here.is_city and "b" not in st.blocked_orders:
                return "b", "join_city_excess_settler"
            if "D" not in st.blocked_orders:
                return "D", "disband_excess_settler"
            if "s" not in st.blocked_orders:
                return "s", "sentry_excess_settler"

        # Stay in the city fat cross (radius 1-2) to road & irrigate neighboring city tiles
        # instead of wandering off into empty tundra!
        if visible_cities:
            best_work = None
            for (dx, dy), key in DIR_TO_KEY.items():
                if (dx, dy) in st.blocked_dirs:
                    continue
                nc, nr = unit_col + dx, unit_row + dy
                t = tile_map.get((nc, nr))
                if t is None or (t.explored and t.is_ocean) or t.is_city:
                    continue
                min_d = min(chebyshev((nc, nr), c) for c in visible_cities)
                # Prefer tiles right in the city fat cross (distance 1-2), with heading momentum
                # so the worker orbits around the city improving different tiles!
                if min_d <= 2:
                    dist_score = 3.0 if min_d == 1 else 2.5
                else:
                    dist_score = -float(min_d)
                momentum = 0.6 if st.last_heading == (dx, dy) else 0.0
                score = dist_score + momentum
                if best_work is None or score > best_work[0]:
                    best_work = (score, key, (dx, dy))
            if best_work is not None:
                st.last_heading = best_work[2]
                return best_work[1], "settler_orbit_improve_city"

        return explore_step(allow_ocean=False)

    # --- NAVAL UNITS ---
    if unit_type in NAVAL_UNITS:
        return explore_step(allow_ocean=True)

    # --- DEFENDERS & LAND ATTACKERS ---
    if unit_type in DEFENDER_ORDER or unit_type in ATTACKER_ORDER:
        # Fortify when standing inside a city tile
        if here is not None and here.is_city:
            return "f", "fortify_city_garrison"
        # Past Turn 15, walk back into an adjacent/nearby visible city ONLY when unobstructed;
        # never bounce into enemy ZOC or rival cities for 300 turns!
        if turn >= 15 and visible_cities and nearest_city_dist <= 2 and not st.blocked_dirs:
            nearest_city = min(visible_cities, key=lambda c: chebyshev((unit_col, unit_row), c))
            moved = step_toward(nearest_city, allow_ocean=False)
            if moved:
                st.last_heading = moved[1]
                return moved[0], "return_garrison_to_city"
        # Disband obsolete stranded military units in Republic era so they never cause
        # permanent +1 unhappy & -1 shield/turn (or ZOC popup loops)!
        if (
            turn >= 100
            and (unit_type in ("Militia", "Phalanx") or unit_type in ATTACKER_ORDER)
            and "D" not in st.blocked_orders
        ):
            return "D", "disband_stranded_republic_unit"
        # Fortify stranded modern defenders (or any ZOC-blocked defender) cleanly in place
        if turn >= 100 or len(st.blocked_dirs) >= 2:
            return "f", "fortify_field_position"
        if turn >= 15 and visible_cities:
            nearest_city = min(visible_cities, key=lambda c: chebyshev((unit_col, unit_row), c))
            moved = step_toward(nearest_city, allow_ocean=False)
            if moved:
                st.last_heading = moved[1]
                return moved[0], "return_garrison_to_city"
        return explore_step(allow_ocean=False)

    # --- CARAVAN / DIPLOMAT / AIR ---
    if unit_type in ("Caravan", "Diplomat", "Fighter", "Bomber", "Nuclear"):
        return "s", "sentry_specialist"

    # --- OTHER SCOUTS ---
    return explore_step(allow_ocean=False)
