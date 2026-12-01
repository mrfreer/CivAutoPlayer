"""Isolated read-only RAM oracle for scoring pure-vision perception & outcomes."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional

import gamestate
from civ_env.types import ScreenKind
from civ_world.belief import WorldBelief


class GameOutcome(str, Enum):
    IN_PROGRESS = "in_progress"
    CONQUEST_VICTORY = "conquest_victory"
    SPACESHIP_VICTORY = "spaceship_victory"
    DEFEAT = "defeat"


@dataclass(frozen=True)
class OracleState:
    civ: int
    native_turn: Optional[int]
    year: int
    gold: int
    tax_rate: int
    science_rate: int
    lux_rate: int
    government: str
    own_cities: int
    own_population: int
    own_units: int
    rival_cities: int
    rival_units: int
    selected_unit_type: Optional[str] = None
    selected_unit_moves: Optional[float] = None
    selected_unit_veteran: Optional[bool] = None
    selected_unit_pos: Optional[tuple[int, int]] = None


@dataclass(frozen=True)
class PerceptionScore:
    year_match: Optional[bool]
    gold_match: Optional[bool]
    rates_match: Optional[bool]
    unit_type_match: Optional[bool]
    unit_moves_match: Optional[bool]
    unit_veteran_match: Optional[bool]
    checks_passed: int
    checks_total: int

    @property
    def accuracy(self) -> float:
        return self.checks_passed / self.checks_total if self.checks_total else 1.0


def extract_oracle_state(snapshot: gamestate.Snapshot, me: int) -> OracleState:
    """Decode ground-truth empire & rival totals from a read-only RAM snapshot."""
    tax = snapshot.tax_rate(me)
    sci = snapshot.science_rate(me)
    lux = max(0, 100 - tax - sci)
    own_cities = snapshot.cities(me)
    own_units = snapshot.units(me)

    rival_cities = [c for c in snapshot.cities() if c["owner"] not in (0, me)]
    rival_units = [u for u in snapshot.units() if u["civ"] not in (0, me)]

    sel_id = snapshot.selected_unit_id(me)
    sel_unit = next((u for u in own_units if u["id"] == sel_id), None) if sel_id is not None else None

    return OracleState(
        civ=me,
        native_turn=snapshot.native_turn,
        year=snapshot.year,
        gold=snapshot.gold(me),
        tax_rate=tax,
        science_rate=sci,
        lux_rate=lux,
        government=str(snapshot.government(me)),
        own_cities=len(own_cities),
        own_population=sum(c["size"] for c in own_cities),
        own_units=len(own_units),
        rival_cities=len(rival_cities),
        rival_units=len(rival_units),
        selected_unit_type=sel_unit["type"] if sel_unit else None,
        selected_unit_moves=sel_unit["moves"] if sel_unit else None,
        selected_unit_veteran=sel_unit["veteran"] if sel_unit else None,
        selected_unit_pos=(sel_unit["x"], sel_unit["y"]) if sel_unit else None,
    )


def detect_outcome(
    oracle: OracleState,
    *,
    had_cities: bool,
    screen: ScreenKind = ScreenKind.MAP,
) -> GameOutcome:
    """Automated Victory & Defeat classification from ground-truth RAM + screen."""
    if screen == ScreenKind.VICTORY:
        return GameOutcome.SPACESHIP_VICTORY
    if screen == ScreenKind.DEFEAT:
        return GameOutcome.DEFEAT
    if had_cities and oracle.own_cities == 0 and oracle.own_units == 0:
        return GameOutcome.DEFEAT
    if (
        had_cities
        and oracle.own_cities > 0
        and (oracle.native_turn is None or oracle.native_turn >= 2)
        and oracle.rival_cities == 0
        and oracle.rival_units == 0
    ):
        return GameOutcome.CONQUEST_VICTORY
    return GameOutcome.IN_PROGRESS


def score_perception(belief: WorldBelief, oracle: OracleState) -> PerceptionScore:
    """Compare pure-vision ``WorldBelief`` fields against ground-truth RAM."""
    year_m = (belief.year == oracle.year) if belief.year is not None else False
    gold_m = (belief.gold == oracle.gold) if belief.gold is not None else False
    rates_m = (
        (belief.tax_rate == oracle.tax_rate
         and belief.science_rate == oracle.science_rate
         and belief.lux_rate == oracle.lux_rate)
        if None not in (belief.tax_rate, belief.science_rate, belief.lux_rate)
        else False
    )

    u_type_m = u_moves_m = u_vet_m = None
    if oracle.selected_unit_type is not None:
        if belief.active_unit is None:
            u_type_m = u_moves_m = u_vet_m = False
        else:
            u_type_m = belief.active_unit.unit_type == oracle.selected_unit_type
            u_moves_m = abs(belief.active_unit.moves - (oracle.selected_unit_moves or 0.0)) < 0.05
            u_vet_m = belief.active_unit.veteran == oracle.selected_unit_veteran

    checks = [v for v in (year_m, gold_m, rates_m, u_type_m, u_moves_m, u_vet_m) if v is not None]
    return PerceptionScore(
        year_match=year_m,
        gold_match=gold_m,
        rates_match=rates_m,
        unit_type_match=u_type_m,
        unit_moves_match=u_moves_m,
        unit_veteran_match=u_vet_m,
        checks_passed=sum(bool(c) for c in checks),
        checks_total=len(checks),
    )
