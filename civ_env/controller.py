"""Pure-vision UI State Machine Controller for Civilization I (DOSBox).

Architectural invariants (enforced by test_architecture_boundaries.py):
- Zero imports of ``gamestate`` or ``terrain`` (100% pure vision-only!).
- Explicit ``ScreenKind`` dispatch table (no 155-attribute God Object).
- Event-driven change polling (40 ms cadence) instead of long fixed sleeps.
- Bounded consecutive-error budget and stall stops (never spins infinitely).
- Every action returns a typed ``ActionResult``.
"""
from __future__ import annotations

import difflib
import time
from typing import Callable, Optional, Sequence

import numpy as np
from PIL import Image

import diplomacy
import menus
import ocr
import production
import quiz
import winio
from civ_env.advisors import decode_f1_city_status, decode_f6_science_report
from civ_env.city_screen import pop_to_city_size
from civ_env.panel import normalize_frame
from civ_env.screen import _PixelFrame, observe_frame
from civ_env.tiles import locate_blinking_unit, scan_viewport_tiles
from civ_env.types import ActionResult, ActionStatus, ScreenKind, VisionObservation
from civ_strategy.science_agent import (
    DIR_TO_KEY,
    ScienceAgentState,
    choose_government,
    choose_production,
    choose_rate_adjustment,
    choose_research,
    choose_unit_action,
    should_switch_production,
)
from civ_strategy.civ1_rules import (
    CIV1_BUILDINGS,
    CIV1_SPACESHIP_PARTS,
    CIV1_WONDERS,
    GOVERNMENT_ORDER_SCIENCE,
)
from civ_world.belief import CityBelief, WorldBelief

CHANGE_BUTTON = (247, 110)
BUY_BUTTON = (303, 110)
RUSH_BUY_PRIORITY = (
    "SS Module",
    "SS Component",
    "SS Structural",
    "Apollo Program",
    "Temple",
    "Library",
    "MarketPlace",
    "Bank",
    "City Walls",
    "University",
    "Factory",
    "Cathedral",
)

KEY_TO_DIR = {v: k for k, v in DIR_TO_KEY.items()}
DANGER_PHRASES = ("quit", "retire", "save game", "load a game", "save to disk", "escape to cancel", "drive contains")
KEY_TECH_WATCH = ("Monarchy", "The Republic", "Democracy", "Railroad", "Space Flight", "Plastics", "Robotics", "Superconductor")
GOV_FOR_TECH = {"Monarchy": "Monarchy", "The Republic": "Republic", "Democracy": "Democracy"}


class ControllerStop(RuntimeError):
    """Explicit bounded termination from the pure-vision controller."""


class VisionController:
    """Drives Civ I strictly from 320x200 frames and keyboard/mouse inputs."""

    def __init__(
        self,
        capture_fn: Callable[[], Image.Image],
        send_key_fn: Callable[[str], None],
        *,
        send_key_mods_fn: Optional[Callable[[str, list[str]], None]] = None,
        send_click_fn: Optional[Callable[[int, int], None]] = None,
        type_text_fn: Optional[Callable[[str], None]] = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        clock_fn: Callable[[], float] = time.monotonic,
        prereq_map: Optional[dict[str, list[str]]] = None,
        max_consecutive_errors: int = 5,
        max_stall_steps: int = 12,
        target_cities: int = 8,
    ) -> None:
        self.capture = capture_fn
        self.send_key = send_key_fn
        self.send_key_mods = send_key_mods_fn
        self.send_click = send_click_fn
        self.type_text = type_text_fn
        self.sleep = sleep_fn
        self.clock = clock_fn
        self.belief = WorldBelief()
        self.belief.government = "Despotism"
        self.agent = ScienceAgentState(target_cities=target_cities)
        self.prereq_map = prereq_map if prereq_map is not None else self._load_prereqs()
        self.max_consecutive_errors = max_consecutive_errors
        self.max_stall_steps = max_stall_steps

        self.consecutive_errors = 0
        self.stall_count = 0
        self.unknown_streak = 0
        self.idle_map_streak = 0
        self.last_frame_sig: Optional[bytes] = None
        self.last_popup_sig: Optional[bytes] = None
        self.popup_stall_count: int = 0
        self.last_action: Optional[ActionResult] = None
        self.steps_taken = 0
        self.transition_since: Optional[float] = None
        self.has_disorder: bool = False
        self.last_disorder_turn: int = -99
        self._disorder_lux_start_turn: Optional[int] = None
        self.last_rate_adjust_turn: int = -99
        self.last_revolution_turn: int = -99
        self.last_f1_sync_turn: int = -99
        self.last_f6_sync_turn: int = -99
        self.last_buy_turn: int = -99
        self.pending_city_change: bool = False
        self.pending_city_buy: bool = False
        self.pending_switch_city: Optional[str] = None
        self.pending_buy_city: Optional[str] = None
        self._pending_buy_target_name: Optional[str] = None
        self.spaceship_screens_seen: int = 0
        self.last_spaceship_img: Optional[Image.Image] = None
        self.last_f6_img: Optional[Image.Image] = None
        self._max_mass_tons_seen: int = 0
        self.victory_detected: bool = False
        self._democracy_fell: bool = False
        self.options_configured: bool = False
        self._last_unit_turn_key: Optional[tuple] = None
        self._same_unit_steps: int = 0
        self._unit_identity_turn_key: Optional[tuple] = None
        self._unit_identity_steps: int = 0
        self._last_failed_buy_gold: dict[str, int] = {}
        self._prod_more_flips: int = 0
        self._prod_menu_streak: int = 0
        self._apollo_completed: bool = False
        self._apollo_bought_turn: Optional[int] = None
        self._ss_bought_turn_by_city: dict[str, int] = {}
        self._last_subpart_turn: dict[str, int] = {}
        self._failed_switch_turn: dict[str, int] = {}
        self._last_spaceship_check_turn: int = -99
        self._ss_subparts_picked: dict[str, int] = {
            "Propulsion": 0,
            "Fuel": 0,
            "Habitation": 0,
            "Life Support": 0,
            "Solar Panel": 0,
        }

    @staticmethod
    def _load_prereqs() -> dict[str, list[str]]:
        try:
            return quiz.library()[0]
        except Exception:
            return {}

    def _frame_sig(self, img: Image.Image) -> bytes:
        arr = np.asarray(normalize_frame(img))
        return arr[::4, ::4].tobytes()

    def _wait_for_change(
        self,
        before_sig: bytes,
        timeout_s: float = 0.8,
        poll_s: float = 0.04,
    ) -> tuple[bool, Image.Image]:
        """Event-driven frame wait: returns immediately once pixels change."""
        deadline = self.clock() + timeout_s
        latest = self.capture()
        while self.clock() < deadline:
            if self._frame_sig(latest) != before_sig:
                return True, latest
            self.sleep(poll_s)
            latest = self.capture()
        return (self._frame_sig(latest) != before_sig), latest

    def _select_menu_item(
        self,
        img: Image.Image,
        items: Sequence[tuple[str, int, int]],
        target_name: str,
        *,
        reader: Callable,
        highlight_fn: Callable = production.highlighted_item,
    ) -> bool:
        """Navigate a Civ I menu with highlight verification before pressing Enter."""
        names = [name for name, _, _ in items]
        if target_name not in names:
            return False
        want_idx = names.index(target_name)
        cur_img = img

        for _ in range(len(items) + 4):
            pf = _PixelFrame(cur_img)
            cur_items = reader(pf)
            if isinstance(cur_items, tuple):
                cur_items = cur_items[1]
            if not cur_items:
                return True  # menu already closed
            cur_names = [n for n, _, _ in cur_items]
            if target_name not in cur_names:
                return False
            want_idx = cur_names.index(target_name)
            hl = highlight_fn(pf, cur_items)
            if hl == want_idx:
                sig = self._frame_sig(cur_img)
                self.send_key("enter")
                changed, _ = self._wait_for_change(sig, timeout_s=0.9)
                return changed
            direction = "down" if (hl is None or hl < want_idx) else "up"
            sig = self._frame_sig(cur_img)
            self.send_key(direction)
            _, cur_img = self._wait_for_change(sig, timeout_s=0.35)
        return False

    def step(self) -> tuple[VisionObservation, ActionResult]:
        """Execute one verified observe -> decide -> act -> verify cycle."""
        t0 = self.clock()
        self.steps_taken += 1
        try:
            img = self.capture()
            obs = observe_frame(img, captured_at=t0)
            self.belief.update(obs)
            result = self._dispatch(img, obs, t0)
            self.consecutive_errors = 0
            self.last_action = result
            return obs, result
        except ControllerStop:
            raise
        except Exception as exc:
            self.consecutive_errors += 1
            if self.consecutive_errors >= self.max_consecutive_errors:
                raise ControllerStop(f"consecutive_errors:{type(exc).__name__}:{exc}") from exc
            self.sleep(0.25)
            err_obs = VisionObservation(screen=ScreenKind.UNKNOWN, captured_at=self.clock())
            res = ActionResult(
                action="error_backoff",
                status=ActionStatus.FAILED,
                before_screen=ScreenKind.UNKNOWN,
                after_screen=ScreenKind.UNKNOWN,
                elapsed_s=self.clock() - t0,
                reason=f"{type(exc).__name__}:{exc}",
            )
            self.last_action = res
            return err_obs, res

    def _dispatch(
        self,
        img: Image.Image,
        obs: VisionObservation,
        t0: float,
    ) -> ActionResult:
        screen = obs.screen
        if screen != ScreenKind.UNKNOWN:
            self.unknown_streak = 0
        if screen != ScreenKind.MAP:
            self.idle_map_streak = 0
        if screen != ScreenKind.PRODUCTION_MENU:
            self._prod_more_flips = 0
            self._prod_menu_streak = 0

        if screen in (ScreenKind.DEFEAT, ScreenKind.VICTORY):
            if screen == ScreenKind.VICTORY:
                self.victory_detected = True
            return ActionResult(
                action="terminal_observed",
                status=ActionStatus.VERIFIED,
                before_screen=screen,
                after_screen=screen,
                elapsed_s=self.clock() - t0,
                reason=screen.value,
            )

        if self.agent.spaceship_launched:
            from civ_env.screen import is_hall_of_fame_screen, is_space_cutscene_frame
            import re as _re

            # Parse exact estimated arrival year from "Estimate arrival in YYYY." launch banner
            if self.agent.spaceship_arrival_year is None and screen in (ScreenKind.INFORMATIONAL, ScreenKind.POPUP, ScreenKind.UNKNOWN):
                pf_arr = _PixelFrame(img)
                for ink in ((255, 255, 255), (235, 235, 235)):
                    for _, _, row_t in menus.rows(pf_arr, x0=40, x1=280, y0=70, y1=130, ink=ink):
                        m_arr = _re.search(r"arrival\s+in\s+(\d{4})", row_t, _re.IGNORECASE)
                        if m_arr:
                            self.agent.spaceship_arrival_year = int(m_arr.group(1))
                            break
                    if self.agent.spaceship_arrival_year is not None:
                        break
            arr_yr = self.agent.spaceship_arrival_year
            cur_yr = self.belief.year
            at_arrival = arr_yr is not None and cur_yr is not None and cur_yr >= arr_yr - 1
            if is_hall_of_fame_screen(img) or (at_arrival and is_space_cutscene_frame(img)):
                self.victory_detected = True
                return ActionResult(
                    action="terminal_observed",
                    status=ActionStatus.VERIFIED,
                    before_screen=ScreenKind.VICTORY,
                    after_screen=ScreenKind.VICTORY,
                    elapsed_s=self.clock() - t0,
                    reason="spaceship_alpha_centauri_arrival",
                )

        if screen == ScreenKind.TRANSITION:
            if self.transition_since is None:
                self.transition_since = t0
            elif t0 - self.transition_since > 8.0:
                raise ControllerStop("transition_timeout")
            elif t0 - self.transition_since > 2.5:
                # Safe space probe in case a dark centered-text announcement slipped past
                self.send_key("space")
                self.sleep(0.25)
                return ActionResult(
                    action="transition_probe_space",
                    status=ActionStatus.HANDOFF,
                    before_screen=screen,
                    after_screen=observe_frame(self.capture(), captured_at=self.clock()).screen,
                    elapsed_s=self.clock() - t0,
                )
            self.sleep(0.08)
            return ActionResult(
                action="wait_transition",
                status=ActionStatus.HANDOFF,
                before_screen=screen,
                after_screen=screen,
                elapsed_s=self.clock() - t0,
            )
        self.transition_since = None

        if screen == ScreenKind.CITY_NAME_DIALOG:
            sig = self._frame_sig(img)
            self.send_key("enter")
            changed, after = self._wait_for_change(sig, timeout_s=1.0)
            after_obs = observe_frame(after, captured_at=self.clock())
            if changed:
                self.agent.cities_founded_est += 1
            return ActionResult(
                action="confirm_city_name",
                status=ActionStatus.VERIFIED if changed else ActionStatus.UNCHANGED,
                before_screen=screen,
                after_screen=after_obs.screen,
                elapsed_s=self.clock() - t0,
            )

        if screen == ScreenKind.PRODUCTION_MENU:
            return self._handle_production(img, obs, t0)

        if screen == ScreenKind.SCIENCE_MENU:
            return self._handle_science(img, obs, t0)

        if screen == ScreenKind.GOVERNMENT_MENU:
            return self._handle_government(img, obs, t0)

        if screen == ScreenKind.QUIZ:
            return self._handle_quiz(img, obs, t0)

        if screen == ScreenKind.DIPLOMACY:
            return self._handle_diplomacy(img, obs, t0)

        if screen == ScreenKind.ADVISOR_F1:
            return self._handle_advisor_f1(img, obs, t0)

        if screen == ScreenKind.ADVISOR_F6:
            return self._handle_advisor_f6(img, obs, t0)

        if screen == ScreenKind.SPACESHIP:
            return self._handle_spaceship(img, obs, t0)

        if screen == ScreenKind.CITY:
            if self.pending_city_buy and self.send_click is not None:
                self.pending_city_buy = False
                cname = (
                    (obs.city_screen.name if obs.city_screen and obs.city_screen.name else None)
                    or self._pending_buy_target_name
                    or "City"
                )
                target_key = self._pending_buy_target_name or cname
                self._pending_buy_target_name = None
                sig = self._frame_sig(img)
                self.send_click(*BUY_BUTTON)
                changed, dlg = self._wait_for_change(sig, timeout_s=0.9)
                bought = False
                if changed:
                    pf = _PixelFrame(dlg)
                    yes_hit = menus.find_text(pf, "Yes", x0=40, x1=280, y0=40, y1=180)
                    if yes_hit is None:
                        yes_hit = menus.find_text(pf, "Yes", x0=40, x1=280, y0=40, y1=180, ink=(235, 235, 235))
                    if yes_hit is not None:
                        sig2 = self._frame_sig(dlg)
                        self.send_click(yes_hit[1] + 6, yes_hit[0] + 3)
                        bought, after = self._wait_for_change(sig2, timeout_s=0.9)
                        if (not bought) or menus.find_text(_PixelFrame(after), "Yes", x0=40, x1=280, y0=40, y1=180) is not None:
                            sig3 = self._frame_sig(after)
                            self.send_key("enter")
                            bought, after = self._wait_for_change(sig3, timeout_s=0.9)
                    else:
                        self.send_key("esc")
                        _, after = self._wait_for_change(self._frame_sig(dlg), timeout_s=0.6)
                else:
                    after = dlg
                if bought:
                    self._last_failed_buy_gold.pop(target_key, None)
                    self._last_failed_buy_gold.pop(cname, None)
                    bought_city = self.belief.cities.get(target_key) or self.belief.cities.get(cname)
                    if bought_city and bought_city.current_production == "Apollo Program":
                        self._apollo_bought_turn = self.belief.turns_observed
                    elif bought_city and bought_city.current_production in CIV1_SPACESHIP_PARTS:
                        prod_ss = bought_city.current_production
                        self._ss_bought_turn_by_city[target_key] = self.belief.turns_observed
                        # Only increment SS Structural immediately; SS Module & SS Component
                        # are counted authoritatively by their Type? subpart dialog next turn!
                        if prod_ss == "SS Structural":
                            self.agent.spaceship_parts_built[prod_ss] = (
                                self.agent.spaceship_parts_built.get(prod_ss, 0) + 1
                            )
                else:
                    self._last_failed_buy_gold[target_key] = self.belief.gold or 0
                after_obs = observe_frame(after, captured_at=self.clock())
                self.belief.update(after_obs)
                return ActionResult(
                    action=f"city_rush_buy:{cname}:{'yes' if bought else 'skip'}",
                    status=ActionStatus.VERIFIED if bought else ActionStatus.UNCHANGED,
                    before_screen=screen,
                    after_screen=after_obs.screen,
                    elapsed_s=self.clock() - t0,
                )
            if self.pending_city_change and self.send_click is not None:
                self.pending_city_change = False
                sig = self._frame_sig(img)
                self.send_click(*CHANGE_BUTTON)
                changed, after = self._wait_for_change(sig, timeout_s=0.9)
                if changed:
                    # Wait briefly so DOSBox finishes painting ALL rows (buildings/wonders/SS parts)
                    self.sleep(0.15)
                    after = self.capture()
                after_obs = observe_frame(after, captured_at=self.clock())
                self.belief.update(after_obs)
                return ActionResult(
                    action="city_click_change",
                    status=ActionStatus.VERIFIED if changed else ActionStatus.UNCHANGED,
                    before_screen=screen,
                    after_screen=after_obs.screen,
                    elapsed_s=self.clock() - t0,
                )
            sig = self._frame_sig(img)
            self.send_key("esc")
            changed, after = self._wait_for_change(sig, timeout_s=0.8)
            after_obs = observe_frame(after, captured_at=self.clock())
            return ActionResult(
                action="exit_city_screen",
                status=ActionStatus.VERIFIED if changed else ActionStatus.UNCHANGED,
                before_screen=screen,
                after_screen=after_obs.screen,
                elapsed_s=self.clock() - t0,
            )

        if screen in (ScreenKind.POPUP, ScreenKind.INFORMATIONAL):
            return self._handle_popup(img, obs, t0)

        if screen == ScreenKind.MAP:
            return self._handle_map(img, obs, t0)

        # UNKNOWN screen: count consecutive UNKNOWN frames (immune to blinking panels!),
        # probe space/enter/esc after 3 frames, then fail-closed cleanly.
        sig = self._frame_sig(img)
        self.unknown_streak += 1
        if self.unknown_streak >= max(self.max_stall_steps * 2, 24):
            raise ControllerStop("unknown_screen_stall")
        if self.unknown_streak >= 3:
            probe_keys = ("space", "enter", "esc")
            probe = probe_keys[(self.unknown_streak - 3) % len(probe_keys)]
            self.send_key(probe)
            _, after = self._wait_for_change(sig, timeout_s=0.4)
            after_kind = observe_frame(after, captured_at=self.clock()).screen
        else:
            self.sleep(0.12)
            after_kind = screen
        return ActionResult(
            action="unknown_wait_or_space",
            status=ActionStatus.HANDOFF if after_kind != screen else ActionStatus.UNCHANGED,
            before_screen=screen,
            after_screen=after_kind,
            elapsed_s=self.clock() - t0,
            attempts=self.unknown_streak,
        )

    def _handle_production(self, img: Image.Image, obs: VisionObservation, t0: float) -> ActionResult:
        pf = _PixelFrame(img)
        parsed = production.read_menu(pf)
        if parsed is not None and len(parsed[1]) <= 10:
            # Guard against half-painted Production Menu frames where only top units rendered
            self.sleep(0.12)
            fresh = self.capture()
            parsed2 = production.read_menu(_PixelFrame(fresh))
            if parsed2 is not None and len(parsed2[1]) > len(parsed[1]):
                img = fresh
                parsed = parsed2
        if parsed is None or not parsed[1]:
            return ActionResult("production_empty", ActionStatus.UNCHANGED, obs.screen, obs.screen, self.clock() - t0)
        city_name, items = parsed
        city_name = (city_name or "Capital").strip().title()
        names = [n for n, _, _ in items]
        has_more = "More..." in names
        selectable_names = [n for n in names if n != "More..."]
        if not selectable_names:
            return ActionResult("production_empty", ActionStatus.UNCHANGED, obs.screen, obs.screen, self.clock() - t0)
        # Pure-vision tech inference from unlocked buildable items in the production menu
        if "Apollo Program" in selectable_names or "SS Structural" in selectable_names:
            self.belief.known_techs.add("Space Flight")
        if "Apollo Program" in selectable_names:
            # Authoritative Civ I ground truth: Apollo only appears in the menu if not yet built!
            self._apollo_completed = False
        if "SS Component" in selectable_names:
            self.belief.known_techs.update(("Space Flight", "Plastics"))
        if "SS Module" in selectable_names:
            self.belief.known_techs.update(("Space Flight", "Robotics"))
        if any(p in selectable_names for p in CIV1_SPACESHIP_PARTS):
            self._apollo_completed = True
        city_belief = self.belief.cities.get(city_name)
        if city_belief is None and len(city_name) >= 2:
            low_cn = city_name.lower()
            city_belief = next(
                (cb for k, cb in self.belief.cities.items() if k.lower().startswith(low_cn) or low_cn.startswith(k.lower())),
                None,
            )
            if city_belief is not None:
                city_name = city_belief.name
        city_size = city_belief.size if (city_belief and city_belief.size) else 2
        num_cities = max(len(self.belief.cities), self.agent.cities_founded_est, 1)

        # Account for SS parts ALREADY being built in OTHER productive (non-stalled) cities so
        # 4 cities don't all queue 320-shield SS Modules at once while ignoring stalled/rioting cities!
        other_ss = {"SS Module": 0, "SS Component": 0, "SS Structural": 0}
        for other_name, cb in self.belief.cities.items():
            if (
                other_name.strip().lower() != city_name.strip().lower()
                and cb.current_production in other_ss
                and cb.stalled_f1_checks < 2
            ):
                other_ss[cb.current_production] += 1
        saved_ss = dict(self.agent.spaceship_parts_built)
        for k, v in other_ss.items():
            self.agent.spaceship_parts_built[k] = saved_ss.get(k, 0) + v
        try:
            pick, reason = choose_production(
                city_name,
                selectable_names,
                city_size=city_size,
                num_cities=num_cities,
                is_capital=(num_cities == 1),
                in_disorder=self.has_disorder,
                turn=self.belief.turns_observed,
                known_techs=self.belief.known_techs,
                state=self.agent,
            )
        finally:
            self.agent.spaceship_parts_built = saved_ss
        # Authentic 1991 Civ I pagination: late-game build menus (>26 items) hide Wonders,
        # Apollo Program, and SS Structural/Component/Module on Page 2 behind "more..."!
        in_space_race = "Space Flight" in self.belief.known_techs and not self.agent.spaceship_launched
        want_page2 = (
            has_more
            and self._prod_more_flips == 0
            and (
                (in_space_race and pick not in ("Apollo Program", "SS Module", "SS Component", "SS Structural", "Factory"))
                or reason in (
                    "worker_settler_fallback",
                    "defender_fallback",
                    "generic_available_fallback",
                    "only_option_fallback",
                    "second_city_garrison",
                )
                or pick in ("Barracks", "Palace")
            )
        )
        want_back_to_page1 = (
            has_more
            and self._prod_more_flips == 1
            and reason in ("generic_available_fallback", "only_option_fallback")
            and pick == "Palace"
        )
        if want_page2 or want_back_to_page1:
            self._prod_more_flips += 1
            ok_more = self._select_menu_item(img, items, "More...", reader=production.read_menu)
            if ok_more:
                self.sleep(0.15)
            after_kind = observe_frame(self.capture(), captured_at=self.clock()).screen
            return ActionResult(
                action=f"build:{city_name}:More...",
                status=ActionStatus.VERIFIED if ok_more else ActionStatus.FAILED,
                before_screen=obs.screen,
                after_screen=after_kind,
                elapsed_s=self.clock() - t0,
                reason="production_menu_next_page" if want_page2 else "production_menu_prev_page",
            )

        self._prod_menu_streak += 1
        if self._prod_menu_streak >= 8:
            # Escape any stuck production menu (e.g. obscured by blinking unit/advisor tip)
            sig_esc = self._frame_sig(img)
            self.send_key("esc")
            changed_esc, after_esc = self._wait_for_change(sig_esc, timeout_s=0.8)
            self._prod_menu_streak = 0
            after_kind = observe_frame(after_esc, captured_at=self.clock()).screen
            return ActionResult(
                action=f"build:{city_name}:esc_stuck_menu",
                status=ActionStatus.VERIFIED if changed_esc else ActionStatus.FAILED,
                before_screen=obs.screen,
                after_screen=after_kind,
                elapsed_s=self.clock() - t0,
                reason="production_menu_stuck_escape",
            )

        if self._prod_menu_streak >= 3 and self.send_click is not None:
            # Fallback: click the chosen row directly if Enter failed to dismiss the menu
            pick_row = next(((y, x) for n, y, x in items if n == pick), None)
            if pick_row is not None:
                sig_cl = self._frame_sig(img)
                self.send_click(pick_row[1] + 8, pick_row[0] + 2)
                ok, _ = self._wait_for_change(sig_cl, timeout_s=0.9)
            else:
                ok = self._select_menu_item(img, items, pick, reader=production.read_menu)
        else:
            ok = self._select_menu_item(img, items, pick, reader=production.read_menu)
        if ok:
            self._prod_more_flips = 0
            entry = self.belief.cities.setdefault(city_name, CityBelief(name=city_name))
            entry.current_production = pick
            if pick == "Settlers":
                self.agent.settlers_built += 1
            elif pick in ("Militia", "Phalanx", "Musketeers", "Riflemen", "Mech. Inf."):
                self.agent.defenders_built_by_city[city_name] = (
                    self.agent.defenders_built_by_city.get(city_name, 0) + 1
                )
                self.agent.unit_order_started_turn[city_name] = self.belief.turns_observed
                if pick in ("Musketeers", "Riflemen", "Mech. Inf."):
                    self.agent.modern_defenders_built_by_city[city_name] = (
                        self.agent.modern_defenders_built_by_city.get(city_name, 0) + 1
                    )
            # Note: spaceship_parts_built is updated on ACTUAL completion (subpart popups
            # & F1 completion wraps), not on order start, so we never double-count!
        after_kind = observe_frame(self.capture(), captured_at=self.clock()).screen
        return ActionResult(
            action=f"build:{city_name}:{pick}",
            status=ActionStatus.VERIFIED if ok else ActionStatus.FAILED,
            before_screen=obs.screen,
            after_screen=after_kind,
            elapsed_s=self.clock() - t0,
            reason=reason,
        )

    def _handle_science(self, img: Image.Image, obs: VisionObservation, t0: float) -> ActionResult:
        pf = _PixelFrame(img)
        parsed = menus.read_science_menu(pf)
        items = parsed[1] if parsed else []
        if not items:
            return ActionResult("science_empty", ActionStatus.UNCHANGED, obs.screen, obs.screen, self.clock() - t0)
        names = [n for n, _, _ in items]
        pick, reason = choose_research(names, self.prereq_map)
        ok = self._select_menu_item(img, items, pick, reader=menus.read_science_menu)
        if ok:
            if self.belief.current_research and self.belief.current_research != pick:
                self.belief.known_techs.add(self.belief.current_research)
            self.belief.current_research = pick
        after = self.capture()
        after_obs = observe_frame(after, captured_at=self.clock())
        self.belief.update(after_obs)
        return ActionResult(
            action=f"research:{pick}",
            status=ActionStatus.VERIFIED if ok else ActionStatus.FAILED,
            before_screen=obs.screen,
            after_screen=after_obs.screen,
            elapsed_s=self.clock() - t0,
            reason=reason,
        )

    def _handle_government(self, img: Image.Image, obs: VisionObservation, t0: float) -> ActionResult:
        pf = _PixelFrame(img)
        parsed = menus.read_government_menu(pf)
        items = parsed[1] if parsed else []
        if not items:
            return ActionResult("gov_empty", ActionStatus.UNCHANGED, obs.screen, obs.screen, self.clock() - t0)
        names = [n for n, _, _ in items]
        num_cities = max(len(self.belief.cities), self.agent.cities_founded_est, 1)
        temples_pending = any(c.current_production == "Temple" for c in self.belief.cities.values())
        pick, reason = choose_government(
            names,
            num_cities=num_cities,
            turn=self.belief.turns_observed,
            has_disorder=self.has_disorder or self._democracy_fell or self.belief.turns_observed >= 250,
            temples_pending=temples_pending,
        )
        if pick is None:
            return ActionResult("gov_none", ActionStatus.FAILED, obs.screen, obs.screen, self.clock() - t0)
        ok = self._select_menu_item(img, items, pick, reader=menus.read_government_menu)
        if ok:
            self.belief.government = pick
        after = self.capture()
        after_obs = observe_frame(after, captured_at=self.clock())
        self.belief.update(after_obs)
        return ActionResult(
            action=f"government:{pick}",
            status=ActionStatus.VERIFIED if ok else ActionStatus.FAILED,
            before_screen=obs.screen,
            after_screen=after_obs.screen,
            elapsed_s=self.clock() - t0,
            reason=reason,
        )

    def _handle_quiz(self, img: Image.Image, obs: VisionObservation, t0: float) -> ActionResult:
        pf = _PixelFrame(img)
        options = quiz.read_options(pf)
        names = [name for name, _ in options]
        assessment = quiz.assess(pf.img, names)
        pick = assessment.get("answer")
        reason = str(assessment.get("reason", ""))
        if not pick:
            # Cross-check legal candidates in the printed manual page range whose
            # prerequisite pair actually appears on screen: if the overall #1 picture
            # match is in that legal set and clearly beats every other legal candidate
            # (or is unique), the answer is verified without false runner-up interference.
            cands = assessment.get("page_option_candidates") or []
            matches = assessment.get("matching_answers") or []
            tech = assessment.get("technology")
            if (
                assessment.get("page_range") is not None
                and tech in cands
                and len(matches) == 1
            ):
                if len(cands) == 1:
                    pick = matches[0]
                    reason = "three_way_page_picture_answer_agree"
                else:
                    _, pics = quiz.library()
                    pic = quiz.crop_picture(pf.img, quiz.QUIZ_PIC_BOX)
                    if pic is not None and tech in pics:
                        scored = sorted(
                            (
                                (float(quiz.similarity(pic, pics[c])), c)
                                for c in cands
                                if c in pics
                            ),
                            reverse=True,
                        )
                        if (
                            len(scored) >= 2
                            and scored[0][1] == tech
                            and scored[0][0] - scored[1][0] >= 0.08
                        ):
                            pick = matches[0]
                            reason = "page_candidates_picture_margin_agree"
            # Mathematical uniqueness: when the printed manual page range intersects the
            # on-screen prerequisite pairs in EXACTLY ONE technology (len(cands) == 1),
            # that prerequisite pair is the unique legal answer in the Civ I manual!
            def _opt_pair(opt_text: str) -> frozenset[str]:
                return frozenset(quiz.canon(p.strip()) for p in opt_text.split(" and "))

            if not pick and assessment.get("page_range") is not None and len(cands) == 1:
                prereqs, _ = quiz.library()
                win_tech = cands[0]
                req = frozenset(quiz.canon(r) for r in prereqs.get(win_tech, ()))
                opt_matches = [n for n in names if _opt_pair(n) == req]
                if len(opt_matches) == 1:
                    pick = opt_matches[0]
                    reason = f"unique_page_option_candidate:{win_tech}"
            # Handle Civilopedia reference crops with extra left/right padding (e.g. Robotics):
            # check horizontal shift-aligned similarity across legal page_option_candidates.
            if not pick and assessment.get("page_range") is not None and cands:
                prereqs, pics = quiz.library()
                pic = quiz.crop_picture(pf.img, quiz.QUIZ_PIC_BOX)
                if pic is not None:
                    def _shift_sim(p, q):
                        if q.shape[1] >= p.shape[1]:
                            return max(float(quiz._aligned_similarity(p, q[:, dx:])) for dx in range(0, q.shape[1] - p.shape[1] + 1))
                        return max(float(quiz._aligned_similarity(p[:, dx:], q)) for dx in range(0, p.shape[1] - q.shape[1] + 1))

                    shifted = sorted(
                        ((_shift_sim(pic, pics[c]), c) for c in cands if c in pics),
                        reverse=True,
                    )
                    if shifted and shifted[0][0] >= 0.80 and (len(shifted) == 1 or shifted[0][0] - shifted[1][0] >= 0.20):
                        win_tech = shifted[0][1]
                        req = frozenset(quiz.canon(r) for r in prereqs.get(win_tech, ()))
                        opt_matches = [n for n in names if _opt_pair(n) == req]
                        if len(opt_matches) == 1:
                            pick = opt_matches[0]
                            reason = f"shift_aligned_page_match:{win_tech}"
        if not pick:
            raise ControllerStop(f"quiz_unverified:{assessment.get('reason')}")
        target_y = dict(options)[pick]
        cur_img = img
        for _ in range(len(options) + 3):
            cur_pf = _PixelFrame(cur_img)
            hl = quiz.highlighted_option(cur_pf, options)
            if hl is not None and options[hl][0] == pick:
                sig = self._frame_sig(cur_img)
                self.send_key("enter")
                changed, after = self._wait_for_change(sig, timeout_s=1.0)
                return ActionResult(
                    action=f"quiz:{assessment.get('technology')}:{pick}",
                    status=ActionStatus.VERIFIED if changed else ActionStatus.FAILED,
                    before_screen=obs.screen,
                    after_screen=observe_frame(after, captured_at=self.clock()).screen,
                    elapsed_s=self.clock() - t0,
                    reason=reason,
                )
            cur_y = options[hl][1] if hl is not None else options[0][1]
            sig = self._frame_sig(cur_img)
            self.send_key("down" if cur_y < target_y else "up")
            _, cur_img = self._wait_for_change(sig, timeout_s=0.35)
        raise ControllerStop("quiz_navigation_failed")

    def _handle_diplomacy(self, img: Image.Image, obs: VisionObservation, t0: float) -> ActionResult:
        pf = _PixelFrame(img)
        rows = diplomacy.options(pf)
        if not rows:
            sig = self._frame_sig(img)
            self.send_key("space")
            changed, after = self._wait_for_change(sig, timeout_s=0.8)
            return ActionResult(
                action="diplomacy_ack",
                status=ActionStatus.VERIFIED if changed else ActionStatus.UNCHANGED,
                before_screen=obs.screen,
                after_screen=observe_frame(after, captured_at=self.clock()).screen,
                elapsed_s=self.clock() - t0,
            )
        want, why = diplomacy.peace_choice(pf, rows)
        cur_img = img
        for _ in range(len(rows) + 3):
            cur_pf = _PixelFrame(cur_img)
            cur_rows = diplomacy.options(cur_pf)
            if not cur_rows:
                break
            hl = diplomacy.highlighted(cur_pf, cur_rows)
            if hl == want:
                sig = self._frame_sig(cur_img)
                self.send_key("enter")
                changed, after = self._wait_for_change(sig, timeout_s=0.9)
                return ActionResult(
                    action=f"diplomacy_choice:{want}",
                    status=ActionStatus.VERIFIED if changed else ActionStatus.UNCHANGED,
                    before_screen=obs.screen,
                    after_screen=observe_frame(after, captured_at=self.clock()).screen,
                    elapsed_s=self.clock() - t0,
                    reason=why,
                )
            sig = self._frame_sig(cur_img)
            self.send_key("down" if (hl is None or hl < want) else "up")
            _, cur_img = self._wait_for_change(sig, timeout_s=0.35)
        return ActionResult("diplomacy_stalled", ActionStatus.FAILED, obs.screen, obs.screen, self.clock() - t0)

    def _open_top_menu(self, img: Image.Image, shortcut: str, label: str) -> Optional[Image.Image]:
        """Open a top-bar menu via Alt+<shortcut> (with retry if swallowed) and click ``label``."""
        if self.send_key_mods is None or self.send_click is None:
            return None
        cur_img = img
        hit = None
        menu_img = cur_img
        for attempt in range(3):
            if attempt > 0:
                self.send_key("esc")
                self.sleep(0.18)
                cur_img = self.capture()
            else:
                self.sleep(0.08)
            sig = self._frame_sig(cur_img)
            self.send_key_mods(shortcut, ["alt"])
            changed, menu_img = self._wait_for_change(sig, timeout_s=0.7)
            if not changed:
                continue
            self.sleep(0.10)
            menu_img = self.capture()
            pf = _PixelFrame(menu_img)
            hit = menus.find_text(pf, label, x0=0, x1=318, y0=8, y1=190)
            if hit is not None:
                break
        if hit is None:
            self.send_key("esc")
            return None
        sig2 = self._frame_sig(menu_img)
        self.send_click(hit[1] + 4, hit[0] + 3)
        changed2, dialog_img = self._wait_for_change(sig2, timeout_s=0.9)
        return dialog_img if changed2 else None

    def _open_game_menu(self, img: Image.Image, label: str) -> Optional[Image.Image]:
        """Open GAME menu via Alt+G (with retry if swallowed) and click ``label``."""
        return self._open_top_menu(img, "g", label)

    def _open_orders_menu(self, img: Image.Image, label: str) -> Optional[Image.Image]:
        """Open ORDERS menu via Alt+O (reliable in background mode) and click ``label``."""
        return self._open_top_menu(img, "o", label)

    def _select_dialog_row_by_text(self, dialog_img: Image.Image, needle: str) -> bool:
        """Click a verified text row inside an open Tax/Luxury/Revolution dialog."""
        if self.send_click is None:
            return False
        pf = _PixelFrame(dialog_img)
        hit = menus.find_text(pf, needle)
        if hit is None:
            self.send_key("esc")
            return False
        sig = self._frame_sig(dialog_img)
        self.send_click(hit[1], hit[0] + 3)
        changed, _ = self._wait_for_change(sig, timeout_s=0.8)
        if not changed:
            self.send_key("enter")
            changed, _ = self._wait_for_change(sig, timeout_s=0.8)
        return changed

    def _desired_government_upgrade(self) -> Optional[str]:
        """Return target government name if we know a better tech than current gov."""
        cur = self.belief.government or "Despotism"
        try:
            cur_rank = GOVERNMENT_ORDER_SCIENCE.index(cur)
        except ValueError:
            cur_rank = len(GOVERNMENT_ORDER_SCIENCE)
        num_cities = max(len(self.belief.cities), self.agent.cities_founded_est)
        for tech, gov in GOV_FOR_TECH.items():
            if tech in self.belief.known_techs and gov in GOVERNMENT_ORDER_SCIENCE:
                if GOVERNMENT_ORDER_SCIENCE.index(gov) < cur_rank:
                    # Stay in Monarchy while expanding (<5 cities before Turn 120), then
                    # immediately graduate to Republic once 5+ cities exist to capture
                    # 100+ BC turns of Republic +1 Trade/tile before 1 AD tech costs jump!
                    if gov in ("Republic", "Democracy") and num_cities < 5 and self.belief.turns_observed < 120:
                        continue
                    if gov == "Democracy" and (
                        self.has_disorder
                        or self._democracy_fell
                        or "Space Flight" in self.belief.known_techs
                        or self.belief.turns_observed >= 250
                    ):
                        continue
                    return gov
        return None

    def _handle_advisor_f1(self, img: Image.Image, obs: VisionObservation, t0: float) -> ActionResult:
        """Read all cities from F1 City Status; click any city needing a build switch."""
        self.last_f1_sync_turn = self.belief.turns_observed
        status = decode_f1_city_status(img)
        switch_target = None
        switch_reason = ""
        summary_parts: list[str] = []
        if status is not None:
            if status.government:
                if self.belief.government == "Democracy" and status.government == "Anarchy":
                    self._democracy_fell = True
                self.belief.government = status.government
            single_city_size = (
                pop_to_city_size(self.belief.population_people)
                if len(status.cities) == 1 and self.belief.population_people
                else None
            )
            wrapped_cities: set[str] = set()
            for row in status.cities:
                entry = self.belief.cities.setdefault(row.name, CityBelief(name=row.name))
                if (
                    (
                        row.production in CIV1_BUILDINGS
                        or row.production in CIV1_WONDERS
                        or row.production in CIV1_SPACESHIP_PARTS
                    )
                    and entry.last_seen_production == row.production
                    and entry.last_seen_shields is not None
                    and row.shields is not None
                    and row.cost
                    and entry.last_seen_shields * 2 >= row.cost
                    and row.shields < entry.last_seen_shields
                ):
                    if row.production in CIV1_SPACESHIP_PARTS:
                        # A spaceship part just finished! Guard against double-counting
                        # Rush-Buy (within 8 turns) OR Type? subpart dialog (within 8 turns)!
                        prev_buy_t = self._ss_bought_turn_by_city.get(row.name)
                        recently_bought = prev_buy_t is not None and (self.belief.turns_observed - prev_buy_t) <= 8
                        prev_sub_t = self._last_subpart_turn.get(row.production)
                        recently_sub = prev_sub_t is not None and (self.belief.turns_observed - prev_sub_t) <= 8
                        if not recently_bought and not recently_sub:
                            if row.production == "SS Structural":
                                self.agent.spaceship_parts_built["SS Structural"] = (
                                    self.agent.spaceship_parts_built.get("SS Structural", 0) + 1
                                )
                            elif row.production == "SS Component":
                                sub_cmp = self._ss_subparts_picked["Propulsion"] + self._ss_subparts_picked["Fuel"]
                                self.agent.spaceship_parts_built["SS Component"] = max(
                                    sub_cmp,
                                    self.agent.spaceship_parts_built.get("SS Component", 0) + 1,
                                )
                            elif row.production == "SS Module":
                                sub_mod = (
                                    self._ss_subparts_picked["Habitation"]
                                    + self._ss_subparts_picked["Life Support"]
                                    + self._ss_subparts_picked["Solar Panel"]
                                )
                                self.agent.spaceship_parts_built["SS Module"] = max(
                                    sub_mod,
                                    self.agent.spaceship_parts_built.get("SS Module", 0) + 1,
                                )
                        parts = self.agent.spaceship_parts_built
                        str_tgt = max(12, self.agent.structural_target)
                        part_target = {"SS Module": 3, "SS Component": 2, "SS Structural": str_tgt}.get(row.production, str_tgt)
                        need_other = (
                            (parts.get("SS Module", 0) < 3 and "Robotics" in self.belief.known_techs)
                            or (parts.get("SS Component", 0) < 2 and "Plastics" in self.belief.known_techs)
                            or parts.get("SS Structural", 0) < str_tgt
                        )
                        if parts.get(row.production, 0) >= part_target and need_other:
                            wrapped_cities.add(row.name)
                    else:
                        wrapped_cities.add(row.name)
                if single_city_size is not None:
                    entry.size = single_city_size
                elif row.size is not None and (entry.size is None or row.size > entry.size):
                    entry.size = row.size
                if (
                    row.production is not None
                    and row.production == entry.last_seen_production
                    and row.shields is not None
                    and entry.last_seen_shields is not None
                    and row.shields == entry.last_seen_shields
                    and row.shields < 20
                ):
                    entry.stalled_f1_checks += 1
                elif row.shields is not None and (
                    entry.last_seen_shields is None or row.shields != entry.last_seen_shields
                ):
                    entry.stalled_f1_checks = 0
                if row.production is not None:
                    entry.current_production = row.production
                    entry.last_seen_production = row.production
                if row.shields is not None:
                    entry.last_seen_shields = row.shields
                entry.last_seen_year = self.belief.year
                prog_tag = f"({row.shields}/{row.cost})" if (row.shields is not None and row.cost is not None) else ""
                summary_parts.append(f"{row.name}:{entry.size or '?'}:{row.production or '?'}{prog_tag}")
            num_cities = max(len(status.cities), len(self.belief.cities))
            cur_turn = self.belief.turns_observed
            if self._apollo_bought_turn is not None and cur_turn > self._apollo_bought_turn:
                self._apollo_completed = True
            if any(r.production in CIV1_SPACESHIP_PARTS for r in status.cities):
                self._apollo_completed = True
            # Pure-vision tech inference from active Space Race projects shown on F1
            for r in status.cities:
                if r.production in ("Apollo Program", "SS Structural"):
                    self.belief.known_techs.add("Space Flight")
                elif r.production == "SS Component":
                    self.belief.known_techs.update(("Space Flight", "Plastics"))
                elif r.production == "SS Module":
                    self.belief.known_techs.update(("Space Flight", "Robotics"))

            in_space_race = "Space Flight" in self.belief.known_techs and not self.agent.spaceship_launched
            cooldown_turns = 3 if in_space_race else 8

            def _switch_cooled_down(cname: str) -> bool:
                prev = self._failed_switch_turn.get(cname)
                return prev is None or (cur_turn - prev) >= cooldown_turns

            # 1. Detect completed Apollo Program FIRST so it unlocks SS parts immediately;
            # defer SS part rebalancing until AFTER Priority 0 space_race_rush_buy so a failed
            # rebalance switch on one city never blocks Rush-Buying the final SS parts!
            for row in status.cities:
                if row.production != "Apollo Program" or not _switch_cooled_down(row.name):
                    continue
                if row.name in wrapped_cities:
                    self._apollo_completed = True
                    switch_target = row
                    switch_reason = "completed_wrap_switch:Apollo Program"
                    break
                if row.shields is not None and row.cost and row.shields >= row.cost:
                    self._apollo_completed = True
                    switch_target = row
                    switch_reason = "completed_overflow_switch:Apollo Program"
                    break
                if self._apollo_completed:
                    switch_target = row
                    switch_reason = "completed_apollo_switch"
                    break

            apollo_in_progress = (
                not self._apollo_completed
                and any(r.production == "Apollo Program" for r in status.cities)
            )
            # 2. PRIORITY 0: During Space Race, Rush-Buy Apollo Program or SS parts BEFORE
            # any city switch (so an unclickable city NEVER starves our Space Race Rush-Buy!)
            in_space_race = "Space Flight" in self.belief.known_techs and not self.agent.spaceship_launched
            if (
                switch_target is None
                and in_space_race
                and (self.belief.gold or 0) >= 120
                and cur_turn - self.last_buy_turn >= 1
            ):
                space_buy = None
                space_key = (999, 999999)
                parts_now = self.agent.spaceship_parts_built
                str_tgt = max(12, self.agent.structural_target)
                needed_ss = []
                if not self._apollo_completed:
                    needed_ss.append("Apollo Program")
                if parts_now.get("SS Module", 0) < 3:
                    needed_ss.append("SS Module")
                if parts_now.get("SS Component", 0) < 2:
                    needed_ss.append("SS Component")
                if parts_now.get("SS Structural", 0) < str_tgt:
                    needed_ss.append("SS Structural")
                space_projs = tuple(needed_ss) if needed_ss else ("SS Structural", "SS Component", "SS Module")
                cur_gold = self.belief.gold or 0
                higher_in_flight = any(
                    r.production in ("Apollo Program", "SS Module", "SS Component") and r.production in needed_ss
                    for r in status.cities
                )
                for row in status.cities:
                    if row.production in space_projs and _switch_cooled_down(row.name):
                        prev_fail = self._last_failed_buy_gold.get(row.name)
                        if prev_fail is not None and cur_gold < prev_fail + 160:
                            continue
                        est_cost = 999999
                        if row.shields is not None and row.cost is not None:
                            rem = max(0, row.cost - row.shields)
                            # Authentic 1991 Civ I rush-buy cost: Wonders & Spaceship parts cost 4g/shield!
                            mult = 4
                            est_cost = mult * rem
                            if cur_gold + 20 < est_cost:
                                continue
                        # Never burn gold on an SS Structural while an Apollo / SS Module / SS Component
                        # is actively building in another city — save gold to rush-buy the heavy parts!
                        if row.production == "SS Structural" and higher_in_flight and cur_gold < 700:
                            continue
                        # Priority order: Apollo -> SS Module -> SS Component -> SS Structural,
                        # cheapest / most-completed city first within each part type!
                        cand_key = (space_projs.index(row.production), est_cost)
                        if cand_key < space_key:
                            space_key = cand_key
                            space_buy = row
                if space_buy is not None:
                    self.pending_buy_city = space_buy.name
                    self.last_buy_turn = cur_turn
                    sig_sb = self._frame_sig(img)
                    self.send_key("esc")
                    changed, after = self._wait_for_change(sig_sb, timeout_s=0.8)
                    after_obs = observe_frame(after, captured_at=self.clock())
                    self.belief.update(after_obs)
                    return ActionResult(
                        action=f"f1_queue_buy:{space_buy.name}:{space_buy.production}",
                        status=ActionStatus.VERIFIED if changed else ActionStatus.UNCHANGED,
                        before_screen=obs.screen,
                        after_screen=after_obs.screen,
                        elapsed_s=self.clock() - t0,
                        reason="space_race_rush_buy",
                    )

            # 2b. Rebalance completed/fulfilled SS parts onto remaining needed SS part types
            if switch_target is None:
                for row in status.cities:
                    if row.production not in CIV1_SPACESHIP_PARTS or not _switch_cooled_down(row.name):
                        continue
                    if row.name in wrapped_cities:
                        switch_target = row
                        switch_reason = f"completed_wrap_switch:{row.production}"
                        break
                    parts_now = self.agent.spaceship_parts_built
                    str_tgt = max(12, self.agent.structural_target)
                    tgt = {"SS Module": 3, "SS Component": 2, "SS Structural": str_tgt}.get(row.production, str_tgt)
                    in_flight = {
                        k: sum(
                            1
                            for r in status.cities
                            if r.production == k
                            and (self.belief.cities.get(r.name) is None or self.belief.cities[r.name].stalled_f1_checks < 2)
                        )
                        for k in ("SS Module", "SS Component", "SS Structural")
                    }
                    need_other = (
                        (parts_now.get("SS Module", 0) + in_flight["SS Module"] < 3 and "Robotics" in self.belief.known_techs)
                        or (parts_now.get("SS Component", 0) + in_flight["SS Component"] < 2 and "Plastics" in self.belief.known_techs)
                        or (parts_now.get("SS Structural", 0) + in_flight["SS Structural"] < str_tgt)
                    )
                    if parts_now.get(row.production, 0) >= tgt and need_other and (row.shields or 0) <= (row.cost or 160) // 2:
                        switch_target = row
                        switch_reason = f"rebalance_ss_parts:{row.production}"
                        break

            # 3. Completed/wrapped non-space buildings & wonders (respecting per-city backoff)
            if switch_target is None:
                for row in status.cities:
                    if not _switch_cooled_down(row.name):
                        continue
                    if row.name in wrapped_cities:
                        switch_target = row
                        switch_reason = f"completed_wrap_switch:{row.production}"
                        break
                    if row.shields is not None and row.cost and row.shields >= row.cost:
                        switch_target = row
                        switch_reason = f"completed_overflow_switch:{row.production}"
                        break

            if switch_target is None:
                # PRIORITY 0b: Emergency Riot-Relief Rush-Buy (e.g. a rioting city stalled at Temple 3/40!)
                # Spending ~70g to finish a Temple unlocks the city AND drops empire-wide luxury from 20% -> 0%!
                cur_gold = self.belief.gold or 0
                if (
                    not in_space_race
                    and cur_gold >= 90
                    and self.belief.turns_observed - self.last_buy_turn >= 2
                ):
                    riot_buy = None
                    for row in status.cities:
                        if row.production == "Temple" or (self.has_disorder and row.production == "Cathedral"):
                            if row.shields is None or not row.cost:
                                continue
                            prev_fail = self._last_failed_buy_gold.get(row.name)
                            if prev_fail is not None and cur_gold < prev_fail + 160:
                                continue
                            est_cost = (4 if row.shields == 0 else 2) * max(0, row.cost - row.shields)
                            if cur_gold - est_cost >= 10:
                                riot_buy = row
                                break
                    if riot_buy is not None:
                        self.pending_buy_city = riot_buy.name
                        self.last_buy_turn = self.belief.turns_observed
                        sig_rb = self._frame_sig(img)
                        self.send_key("esc")
                        changed, after = self._wait_for_change(sig_rb, timeout_s=0.8)
                        after_obs = observe_frame(after, captured_at=self.clock())
                        self.belief.update(after_obs)
                        return ActionResult(
                            action=f"f1_queue_buy:{riot_buy.name}:{riot_buy.production}",
                            status=ActionStatus.VERIFIED if changed else ActionStatus.UNCHANGED,
                            before_screen=obs.screen,
                            after_screen=after_obs.screen,
                            elapsed_s=self.clock() - t0,
                            reason="riot_relief_temple_buy",
                        )

                # When Space Flight arrives and Apollo Program isn't started yet, inspect highest-shield
                # (tie-broken by largest city size!) cities first so any Wonder pre-build transfers
                # 100% of its shields straight into Apollo Program in our strongest city!
                ordered_rows = (
                    sorted(status.cities, key=lambda r: (r.shields or 0, r.size or 0), reverse=True)
                    if (in_space_race and not apollo_in_progress)
                    else status.cities
                )
                for row in ordered_rows:
                    if not _switch_cooled_down(row.name):
                        continue
                    entry = self.belief.cities.get(row.name)
                    eff_size = (entry.size if entry and entry.size else None) or row.size or 1
                    # Include other cities' in-flight SS parts so should_switch_production never
                    # triggers an endless rebalance_ss_parts loop when other cities already cover Modules/Components!
                    saved_ss_sw = dict(self.agent.spaceship_parts_built)
                    if row.production in CIV1_SPACESHIP_PARTS:
                        for other_r in status.cities:
                            other_cb = self.belief.cities.get(other_r.name)
                            if (
                                other_r.name != row.name
                                and other_r.production in CIV1_SPACESHIP_PARTS
                                and (other_cb is None or other_cb.stalled_f1_checks < 2)
                            ):
                                self.agent.spaceship_parts_built[other_r.production] = (
                                    self.agent.spaceship_parts_built.get(other_r.production, 0) + 1
                                )
                    try:
                        want_switch, why = should_switch_production(
                            row.name,
                            row.production,
                            city_size=eff_size,
                            num_cities=num_cities,
                            shields=row.shields,
                            cost=row.cost,
                            turn=self.belief.turns_observed,
                            apollo_in_progress=apollo_in_progress,
                            has_disorder=self.has_disorder,
                            known_techs=self.belief.known_techs,
                            state=self.agent,
                        )
                    finally:
                        self.agent.spaceship_parts_built = saved_ss_sw
                    if want_switch:
                        switch_target = row
                        switch_reason = why
                        break

        sig = self._frame_sig(img)
        if switch_target is not None:
            if switch_reason.startswith("break_unit_repeat:"):
                self.agent.defenders_built_by_city[switch_target.name] = max(
                    1, self.agent.defenders_built_by_city.get(switch_target.name, 0)
                )
            elif switch_reason.startswith("break_modern_unit_repeat:"):
                done_modern = 3 if self.agent.spaceship_launched else 1
                self.agent.modern_defenders_built_by_city[switch_target.name] = max(
                    done_modern, self.agent.modern_defenders_built_by_city.get(switch_target.name, 0)
                )
            self.pending_switch_city = switch_target.name
            # Fast multi-city sweep: re-check F1 on the next turn so all completed/stalled cities pivot!
            f1_interval = 4 if "Space Flight" in self.belief.known_techs else 6
            recheck_gap = 1
            self.last_f1_sync_turn = self.belief.turns_observed - max(0, f1_interval - recheck_gap)
            self.send_key("esc")
            changed, after = self._wait_for_change(sig, timeout_s=0.8)
            after_obs = observe_frame(after, captured_at=self.clock())
            self.belief.update(after_obs)
            return ActionResult(
                action=f"f1_queue_switch:{switch_target.name}",
                status=ActionStatus.VERIFIED if changed else ActionStatus.UNCHANGED,
                before_screen=obs.screen,
                after_screen=after_obs.screen,
                elapsed_s=self.clock() - t0,
                reason=switch_reason,
            )

        # If no production switch is needed and treasury is healthy (outside Space Race —
        # Priority 0 above already handles all affordable Space Race Rush-Buys cleanly!),
        # rush-buy a high-priority Science/Happiness building while keeping >=120g reserve!
        in_space_race = "Space Flight" in self.belief.known_techs
        buy_min_gold = 350
        buy_cooldown = 8
        if (
            not in_space_race
            and status is not None
            and (self.belief.gold or 0) >= buy_min_gold
            and self.belief.turns_observed - self.last_buy_turn >= buy_cooldown
        ):
            best_buy = None
            best_rank = 999
            cur_gold = self.belief.gold or 0
            for row in status.cities:
                if row.production in RUSH_BUY_PRIORITY:
                    prev_fail = self._last_failed_buy_gold.get(row.name)
                    if prev_fail is not None and cur_gold < prev_fail + 160:
                        continue
                    if not in_space_race and row.shields is not None and row.cost is not None:
                        rem = max(0, row.cost - row.shields)
                        est_cost = (4 if row.shields == 0 else 2) * rem
                        if cur_gold - est_cost < 120:
                            continue
                    rank = RUSH_BUY_PRIORITY.index(row.production)
                    if rank < best_rank:
                        best_rank = rank
                        best_buy = row
            if best_buy is not None:
                self.pending_buy_city = best_buy.name
                self.last_buy_turn = self.belief.turns_observed

        self.send_key("esc")
        changed, after = self._wait_for_change(sig, timeout_s=0.8)
        after_obs = observe_frame(after, captured_at=self.clock())
        self.belief.update(after_obs)
        tag = ",".join(summary_parts[:3]) if summary_parts else "none"
        return ActionResult(
            action=f"f1_synced:{len(summary_parts)}:{tag}",
            status=ActionStatus.VERIFIED if changed else ActionStatus.UNCHANGED,
            before_screen=obs.screen,
            after_screen=after_obs.screen,
            elapsed_s=self.clock() - t0,
        )

    def _handle_spaceship(self, img: Image.Image, obs: VisionObservation, t0: float) -> ActionResult:
        """Handle Civ I's Spaceship screen, Type? subpart picker & launch confirmation."""
        import re as _re
        from civ_env.screen import SPACESHIP_NAVY, SPACESHIP_RED, _find_small_text

        pf = _PixelFrame(img)
        sig = self._frame_sig(img)

        # 1. If already inside "Confirm spaceship launch. / No Launch / Launch CONFIRMED!",
        # confirm launch immediately! (Dialog text on Spaceship screen uses SPACESHIP_NAVY!)
        for ink in (SPACESHIP_NAVY, menus.INK, (235, 235, 235), (255, 255, 255)):
            conf_hit = menus.find_text(pf, "CONFIRMED", x0=20, x1=300, y0=10, y1=190, ink=ink)
            if conf_hit is not None:
                if self.send_click is not None:
                    self.send_click(conf_hit[1] + 8, conf_hit[0] + 3)
                    changed, after = self._wait_for_change(sig, timeout_s=1.0)
                else:
                    changed, after = False, img
                if not changed:
                    self.send_key("down")
                    self.sleep(0.15)
                    self.send_key("enter")
                    changed, after = self._wait_for_change(sig, timeout_s=1.0)
                if changed:
                    self.agent.spaceship_launched = True
                after_obs = observe_frame(after, captured_at=self.clock())
                self.belief.update(after_obs)
                return ActionResult(
                    action="spaceship:launch_confirmed",
                    status=ActionStatus.VERIFIED if changed else ActionStatus.UNCHANGED,
                    before_screen=obs.screen,
                    after_screen=after_obs.screen,
                    elapsed_s=self.clock() - t0,
                    reason="confirm_spaceship_launch",
                )

        # Helper to read live HUD percentages/population from the white right sidebar (x=238..320)
        def _read_hud_pct(ys: tuple[int, ...]) -> Optional[int]:
            for py in ys:
                for pink in (SPACESHIP_RED, SPACESHIP_NAVY, menus.INK):
                    line = ocr.read_line(pf.px, 238, 320, py, ink=pink, learn=False)
                    m = _re.search(r"(\d+)\s*%", line)
                    if m:
                        return int(m.group(1))
            return None

        # 1b. Spaceship Type? subpart picker drawn directly over the Spaceship screen!
        # Uses SPACESHIP_NAVY (0,0,48) ink for option labels inside the grey modal box;
        # scan the entire space viewport (x=0..240, y=8..196) so repositioning around
        # completed SS Structurals never clips option text!
        # IMPORTANT: When 10+ SS Structurals are on the ship, Civ I takes ~0.25-0.45s to
        # finish drawing the ship BEFORE popping up the Type? dialog! If we don't settle-wait
        # before pressing Space, Space lands right on the newly-popped Type? dialog and picks
        # Habitation/Propulsion every single time!
        def _find_sub_opt(cur_pf: _PixelFrame, label: str) -> Optional[tuple[int, int]]:
            for ink in (SPACESHIP_NAVY, menus.INK):
                hit = menus.find_text(cur_pf, label, x0=0, x1=240, y0=8, y1=196, ink=ink)
                if hit is not None:
                    return hit
            return None

        def _scan_sub_opts(cur_pf: _PixelFrame):
            return (
                _find_sub_opt(cur_pf, "Habitation"),
                _find_sub_opt(cur_pf, "Life Support"),
                _find_sub_opt(cur_pf, "Solar Panel"),
                _find_sub_opt(cur_pf, "Propulsion"),
                _find_sub_opt(cur_pf, "Fuel"),
            )

        hab_hit, ls_hit, sol_hit, prop_hit, fuel_hit = _scan_sub_opts(pf)
        if hab_hit is None and prop_hit is None:
            for settle_dt in (0.45, 0.40):
                prev_sig = sig
                self.sleep(settle_dt)
                fresh = self.capture()
                fresh_sig = self._frame_sig(fresh)
                fresh_pf = _PixelFrame(fresh)
                h2, l2, s2, p2, f2 = _scan_sub_opts(fresh_pf)
                img, pf, sig = fresh, fresh_pf, fresh_sig
                hab_hit, ls_hit, sol_hit, prop_hit, fuel_hit = h2, l2, s2, p2, f2
                if hab_hit is not None or prop_hit is not None:
                    break
                if fresh_sig == prev_sig:
                    break

        sub_choice: Optional[tuple[str, int, Optional[tuple[int, int]]]] = None
        if hab_hit is not None and (ls_hit is not None or sol_hit is not None):
            pop_line = ocr.read_line(pf.px, 238, 320, 24, ink=SPACESHIP_NAVY, learn=False)
            pop_digits = "".join(ch for ch in pop_line if ch.isdigit())
            pop_val = int(pop_digits) if pop_digits else None
            support_pct = _read_hud_pct((32, 31, 33))
            energy_pct = _read_hud_pct((40, 39, 41))
            sub = self._ss_subparts_picked
            # NEVER let HUD pop_val==0 (from an unconnected Habitation before Structurals finish!)
            # force a duplicate Habitation when we already picked Habitation >= 1 — EXCEPT when
            # Support is already 100% (proving Modules ARE connected and Habitation is genuinely missing,
            # e.g. after capital capture wiped the old ship!).
            if (sub.get("Habitation", 0) == 0 and (pop_val is None or pop_val == 0)) or (
                pop_val == 0 and support_pct is not None and support_pct >= 100
            ):
                sub_choice = ("Habitation", 0, hab_hit)
            elif sub.get("Life Support", 0) < sub.get("Habitation", 0) or (
                sub.get("Life Support", 0) == 0 and (support_pct is None or support_pct < 100)
            ):
                sub_choice = ("Life Support", 1, ls_hit)
            elif sub.get("Solar Panel", 0) == 0 or (
                energy_pct is not None and energy_pct < 100 and sub.get("Solar Panel", 0) <= sub.get("Life Support", 0)
            ):
                sub_choice = ("Solar Panel", 2, sol_hit)
            else:
                mod_opts = [
                    ("Habitation", 0, hab_hit),
                    ("Life Support", 1, ls_hit),
                    ("Solar Panel", 2, sol_hit),
                ]
                sub_choice = min(mod_opts, key=lambda item: sub.get(item[0], 0))
        elif prop_hit is not None and fuel_hit is not None:
            fuel_pct = _read_hud_pct((72, 71, 73))
            sub = self._ss_subparts_picked
            if sub.get("Propulsion", 0) == 0:
                sub_choice = ("Propulsion", 0, prop_hit)
            elif (fuel_pct is not None and fuel_pct < 100) or sub.get("Fuel", 0) < sub.get("Propulsion", 0):
                sub_choice = ("Fuel", 1, fuel_hit)
            elif sub.get("Propulsion", 0) <= sub.get("Fuel", 0):
                sub_choice = ("Propulsion", 0, prop_hit)
            else:
                sub_choice = ("Fuel", 1, fuel_hit)

        if sub_choice is not None:
            sub_name, sub_idx, sub_hit = sub_choice
            changed = False
            after = img
            if sub_hit is not None and self.send_click is not None:
                self.send_click(sub_hit[1] + 12, sub_hit[0] + 3)
                changed, after = self._wait_for_change(sig, timeout_s=0.7)
                if changed:
                    pf_chk = _PixelFrame(after)
                    if any(
                        menus.find_text(pf_chk, lbl, x0=0, x1=240, y0=8, y1=196, ink=SPACESHIP_NAVY) is not None
                        for lbl in ("Habitation", "Propulsion")
                    ):
                        sig_chk = self._frame_sig(after)
                        self.send_key("enter")
                        _, after = self._wait_for_change(sig_chk, timeout_s=0.7)
            if not changed:
                for _ in range(sub_idx):
                    self.send_key("down")
                    self.sleep(0.10)
                self.send_key("enter")
                changed, after = self._wait_for_change(sig, timeout_s=0.8)
            self._ss_subparts_picked[sub_name] = self._ss_subparts_picked.get(sub_name, 0) + 1
            if sub_name in ("Propulsion", "Fuel"):
                self._last_subpart_turn["SS Component"] = self.belief.turns_observed
                self.agent.spaceship_parts_built["SS Component"] = max(
                    self.agent.spaceship_parts_built.get("SS Component", 0),
                    self._ss_subparts_picked["Propulsion"] + self._ss_subparts_picked["Fuel"],
                )
            else:
                self._last_subpart_turn["SS Module"] = self.belief.turns_observed
                self.agent.spaceship_parts_built["SS Module"] = max(
                    self.agent.spaceship_parts_built.get("SS Module", 0),
                    self._ss_subparts_picked["Habitation"]
                    + self._ss_subparts_picked["Life Support"]
                    + self._ss_subparts_picked["Solar Panel"],
                )
            after_obs = observe_frame(after, captured_at=self.clock())
            self.belief.update(after_obs)
            return ActionResult(
                action=f"spaceship_subpart:{sub_name}",
                status=ActionStatus.VERIFIED if changed else ActionStatus.UNCHANGED,
                before_screen=obs.screen,
                after_screen=after_obs.screen,
                elapsed_s=self.clock() - t0,
                reason=f"spaceship_type_dialog:idx={sub_idx}",
            )

        # Check if ship is already marked "Launched!" on the sidebar
        for ink in (SPACESHIP_NAVY, SPACESHIP_RED, menus.INK):
            if menus.find_text(pf, "Launched!", x0=238, x1=320, y0=116, y1=196, ink=ink) is not None:
                self.agent.spaceship_launched = True
                break

        self.spaceship_screens_seen += 1
        self.last_spaceship_img = img.copy()
        # Read live Population, Prob. of Success, Support, Energy, Mass, Fuel & Flight Time from the HUD!
        pop_hud_line = ocr.read_line(pf.px, 238, 320, 24, ink=SPACESHIP_NAVY, learn=False)
        pop_hud_digits = "".join(ch for ch in pop_hud_line if ch.isdigit())
        pop_now = int(pop_hud_digits) if pop_hud_digits else None
        prob_pct = _read_hud_pct((112, 111, 113, 120))
        support_now = _read_hud_pct((32, 31, 33))
        energy_now = _read_hud_pct((40, 39, 41))
        fuel_now = _read_hud_pct((72, 71, 73))
        mass_tons: Optional[int] = None
        for my in (64, 63, 65):
            mass_line = ocr.read_line(pf.px, 238, 320, my, ink=SPACESHIP_NAVY, learn=False)
            mm = _re.search(r"([\d,]+)\s*tons", mass_line, _re.IGNORECASE)
            if mm:
                digits = mm.group(1).replace(",", "")
                if digits.isdigit():
                    mass_tons = int(digits)
                    break
        ft_line = ocr.read_line(pf.px, 238, 320, 88, ink=SPACESHIP_NAVY, learn=False)
        ft_m = _re.search(r"(\d+(?:\.\d+)?)", ft_line)
        flight_years = float(ft_m.group(1)) if ft_m else None

        # Pure-vision Mass -> Structural count inference (100t/Structural, 400t/Component, 1600t/Module):
        # essential when resuming mid-game saves that already have Structurals on the ship!
        sub_now = self._ss_subparts_picked
        if mass_tons is not None and mass_tons >= 100 and (
            (support_now == 0 and energy_now == 0 and fuel_now == 0)
            or (
                sum(sub_now.values()) == 0
                and self.agent.spaceship_parts_built.get("SS Structural", 0) == 0
            )
        ):
            mods_est = sub_now.get("Habitation", 0) + sub_now.get("Life Support", 0) + sub_now.get("Solar Panel", 0)
            cmps_est = sub_now.get("Propulsion", 0) + sub_now.get("Fuel", 0)
            inferred_str = min(39, max(0, (mass_tons - 1600 * mods_est - 400 * cmps_est) // 100))
            if inferred_str > self.agent.spaceship_parts_built.get("SS Structural", 0):
                self.agent.spaceship_parts_built["SS Structural"] = inferred_str
        has_all_subparts = (
            sub_now.get("Habitation", 0) >= 1
            and sub_now.get("Life Support", 0) >= 1
            and sub_now.get("Solar Panel", 0) >= 1
            and sub_now.get("Propulsion", 0) >= 1
            and sub_now.get("Fuel", 0) >= 1
        )
        if mass_tons is not None and mass_tons > self._max_mass_tons_seen:
            self._max_mass_tons_seen = mass_tons

        if not self.agent.spaceship_launched:
            # 1. Ship wiped (e.g. capital captured): ONLY reset when we previously saw a real
            # connected ship (_max_mass_tons_seen >= 400) that dropped to Mass == 0!
            # Unconnected first Components/Modules BEFORE Structurals naturally show Mass == 0!
            if (
                self._max_mass_tons_seen >= 400
                and mass_tons == 0
                and pop_now == 0
                and support_now == 0
                and energy_now == 0
                and fuel_now == 0
                and sum(self.agent.spaceship_parts_built.values()) > 0
            ):
                for k in self._ss_subparts_picked:
                    self._ss_subparts_picked[k] = 0
                for k in self.agent.spaceship_parts_built:
                    self.agent.spaceship_parts_built[k] = 0
                self._max_mass_tons_seen = 0
            # 2. Live HUD shows Population: 00,000 while Support >= 100% (or Prob == 100% with no LAUNCH button!):
            # Modules ARE connected, so Habitation is genuinely missing -> reopen SS Module production immediately!
            elif pop_now == 0 and (
                (support_now is not None and support_now >= 100)
                or (prob_pct is not None and prob_pct >= 50)
            ):
                self._ss_subparts_picked["Habitation"] = 0
                if self.agent.spaceship_parts_built.get("SS Module", 0) >= 3:
                    self.agent.spaceship_parts_built["SS Module"] = 2
            elif prob_pct == 0:
                cur_str = self.agent.spaceship_parts_built.get("SS Structural", 0)
                if (
                    support_now == 100
                    and energy_now == 100
                    and (fuel_now == 0 or (flight_years is not None and flight_years >= 200.0))
                ):
                    # Modules & Solar Panel are 100% connected, so we are missing a connected
                    # Propulsion or Fuel component! Re-open SS Component production if >=10 Structurals
                    # already exist AND bump structural_target to connect it!
                    if cur_str >= 10 and self.agent.spaceship_parts_built.get("SS Component", 0) >= 2:
                        self.agent.spaceship_parts_built["SS Component"] = 1
                    self.agent.structural_target = min(39, max(self.agent.structural_target, cur_str + 3))
                elif has_all_subparts and (energy_now == 0 or support_now == 0 or fuel_now == 0):
                    self.agent.structural_target = min(39, max(self.agent.structural_target, cur_str + 4))

        # Launch immediately once live HUD Prob. of Success is >= 80% (or >= 50% in 2030+)!
        # Never launch a 0%-success ship.
        ready_to_launch = (
            not self.agent.spaceship_launched
            and (
                (prob_pct is not None and prob_pct >= 80)
                or (
                    prob_pct is not None
                    and prob_pct >= 50
                    and self.belief.year is not None
                    and self.belief.year >= 2030
                )
                or (
                    prob_pct is None
                    and self.spaceship_screens_seen >= 15
                )
            )
        )
        if ready_to_launch and self.send_click is not None:
            launch_hit = None
            sp_inks = (
                SPACESHIP_NAVY,
                SPACESHIP_RED,
                (255, 255, 255),
                (235, 235, 235),
                menus.INK,
                (255, 255, 85),
                (255, 255, 150),
                (85, 255, 85),
                (247, 85, 85),
                (12, 227, 235),
                (85, 255, 255),
            )
            for ink in sp_inks:
                launch_hit = menus.find_text(pf, "LAUNCH", x0=236, x1=320, y0=120, y1=198, ink=ink)
                if launch_hit is not None:
                    break
            if launch_hit is None:
                for ink in sp_inks:
                    launch_hit = menus.find_text(pf, "LAUNCH", x0=0, x1=318, y0=80, y1=198, ink=ink)
                    if launch_hit is not None:
                        break
            if launch_hit is None:
                for ink in sp_inks:
                    launch_hit = _find_small_text(pf, "LAUNCH", x0=236, x1=320, y0=120, y1=198, ink=ink)
                    if launch_hit is not None:
                        break
            click_xy: Optional[tuple[int, int]] = None
            if launch_hit is not None:
                click_xy = (launch_hit[1] + 12, launch_hit[0] + 3)
            else:
                # Below '--- X% ---' (y=126..199, x=242..318), the white sidebar is 100% solid
                # white when unlaunchable and draws ONLY the LAUNCH button (x=242..317, y=188..197)!
                arr = np.asarray(pf.img)
                sub_box = arr[126:199, 242:318]
                non_white = (sub_box[:, :, 0] < 240) | (sub_box[:, :, 1] < 240) | (sub_box[:, :, 2] < 240)
                ys_nw, xs_nw = np.where(non_white)
                if len(xs_nw) >= 60:
                    click_xy = (int(np.mean(xs_nw)) + 242, int(np.mean(ys_nw)) + 126)
            if click_xy is not None:
                self.send_click(click_xy[0], click_xy[1])
                changed, after = self._wait_for_change(sig, timeout_s=1.0)
                if changed:
                    # Handle Civ I "Confirm spaceship launch. / No Launch / Launch CONFIRMED!"
                    pf2 = _PixelFrame(after)
                    conf = None
                    for cink in (SPACESHIP_NAVY, menus.INK, (235, 235, 235), (255, 255, 255)):
                        conf = menus.find_text(pf2, "CONFIRMED", x0=20, x1=300, y0=10, y1=190, ink=cink)
                        if conf is not None:
                            break
                    if conf is not None:
                        sig2 = self._frame_sig(after)
                        self.send_click(conf[1] + 8, conf[0] + 3)
                        c2, after = self._wait_for_change(sig2, timeout_s=1.0)
                        if not c2:
                            self.send_key("down")
                            self.sleep(0.15)
                            self.send_key("enter")
                            _, after = self._wait_for_change(sig2, timeout_s=1.0)
                        self.agent.spaceship_launched = True
                        if self.belief.year is not None and flight_years is not None and self.agent.spaceship_arrival_year is None:
                            self.agent.spaceship_arrival_year = self.belief.year + max(1, int(flight_years))
                        # Also check if "Estimate arrival in YYYY." is immediately visible on ``after``
                        pf_la = _PixelFrame(after)
                        for la_ink in ((255, 255, 255), (235, 235, 235)):
                            for _, _, la_txt in menus.rows(pf_la, x0=40, x1=280, y0=70, y1=130, ink=la_ink):
                                m_la = _re.search(r"arrival\s+in\s+(\d{4})", la_txt, _re.IGNORECASE)
                                if m_la:
                                    self.agent.spaceship_arrival_year = int(m_la.group(1))
                                    break
                after_obs = observe_frame(after, captured_at=self.clock())
                self.belief.update(after_obs)
                return ActionResult(
                    action="spaceship:launch",
                    status=ActionStatus.VERIFIED if changed else ActionStatus.UNCHANGED,
                    before_screen=obs.screen,
                    after_screen=after_obs.screen,
                    elapsed_s=self.clock() - t0,
                    reason=f"spaceship_ready_launch:prob={prob_pct}:xy={click_xy[0]},{click_xy[1]}",
                )

        self.send_key("space")
        changed, after = self._wait_for_change(sig, timeout_s=0.8)
        if not changed:
            self.send_key("esc")
            changed, after = self._wait_for_change(sig, timeout_s=0.8)
        after_obs = observe_frame(after, captured_at=self.clock())
        self.belief.update(after_obs)
        return ActionResult(
            action="spaceship:close",
            status=ActionStatus.VERIFIED if changed else ActionStatus.UNCHANGED,
            before_screen=obs.screen,
            after_screen=after_obs.screen,
            elapsed_s=self.clock() - t0,
            reason=f"prob={prob_pct}:sup={support_now}:ene={energy_now}:fuel={fuel_now}:ft={flight_years}",
        )

    def _handle_advisor_f6(self, img: Image.Image, obs: VisionObservation, t0: float) -> ActionResult:
        """Sync exact known technologies & government title from F6 Science Report."""
        self.last_f6_sync_turn = self.belief.turns_observed
        self.last_f6_img = img.copy()
        report = decode_f6_science_report(img)
        if report is not None:
            if report.government:
                self.belief.government = report.government
            self.belief.known_techs.update(report.known_techs)
        sig = self._frame_sig(img)
        self.send_key("esc")
        changed, after = self._wait_for_change(sig, timeout_s=0.8)
        after_obs = observe_frame(after, captured_at=self.clock())
        self.belief.update(after_obs)
        return ActionResult(
            action=f"f6_synced:{len(self.belief.known_techs)}_techs",
            status=ActionStatus.VERIFIED if changed else ActionStatus.UNCHANGED,
            before_screen=obs.screen,
            after_screen=after_obs.screen,
            elapsed_s=self.clock() - t0,
        )

    def _open_city_for_switch(
        self,
        img: Image.Image,
        obs: VisionObservation,
        city_name: str,
        t0: float,
        *,
        for_buy: bool = False,
    ) -> ActionResult:
        """Open ``city_name`` purely via vision (direct tile click or Alt+G FindCity)."""
        assert self.send_click is not None
        cur_img = img
        tiles = scan_viewport_tiles(cur_img)
        vis_cities = [(t.col, t.row) for t in tiles if t.is_city]

        # Fast path: single-city empire and the city is already visible on screen!
        use_findcity = not (len(self.belief.cities) <= 1 and len(vis_cities) == 1)
        if use_findcity and self.type_text is not None:
            dlg = self._open_game_menu(cur_img, "FindCity")
            if dlg is None:
                return ActionResult(
                    action=f"open_city:{city_name}:menu_failed",
                    status=ActionStatus.FAILED,
                    before_screen=obs.screen,
                    after_screen=obs.screen,
                    elapsed_s=self.clock() - t0,
                )
            self.sleep(0.15)
            # Send lowercase to Civ I's case-insensitive FindCity dialog so PostMessageW
            # never drops a capital first letter via lshift!
            self.type_text(city_name.lower())
            self.sleep(0.10)
            sig_fc = self._frame_sig(self.capture())
            self.send_key("enter")
            _, after_fc = self._wait_for_change(sig_fc, timeout_s=1.0)
            self.sleep(0.55)
            cur_img = self.capture()
            cur_obs = observe_frame(cur_img, captured_at=self.clock())
            if cur_obs.screen != ScreenKind.MAP:
                return ActionResult(
                    action=f"open_city:{city_name}:findcity_popup",
                    status=ActionStatus.HANDOFF,
                    before_screen=obs.screen,
                    after_screen=cur_obs.screen,
                    elapsed_s=self.clock() - t0,
                )
            tiles = scan_viewport_tiles(cur_img)
            vis_cities = [(t.col, t.row) for t in tiles if t.is_city]

        if use_findcity:
            # FindCity ALWAYS centers the target city at (7, 6) — NEVER click a neighboring
            # city at (6, 6) or (8, 6) just because a fortified unit hides the city sprite at (7, 6)!
            col, row = 7, 6
        elif vis_cities:
            col, row = min(vis_cities, key=lambda cr: abs(cr[0] - 7) + abs(cr[1] - 6))
        else:
            col, row = 7, 6

        gx = 80 + col * 16 + 8
        gy = 8 + row * 16 + 8
        sig = self._frame_sig(cur_img)
        self.send_click(gx, gy)
        changed, after = self._wait_for_change(sig, timeout_s=0.9)
        after_obs = observe_frame(after, captured_at=self.clock())
        if after_obs.screen == ScreenKind.MAP:
            # Clicking a city tile with an active/fortified unit can select the tile first;
            # a second click opens the City Screen cleanly.
            sig2 = self._frame_sig(after)
            self.send_click(gx, gy)
            changed, after = self._wait_for_change(sig2, timeout_s=0.9)
            after_obs = observe_frame(after, captured_at=self.clock())
        self.belief.update(after_obs)
        name_ok = False
        if after_obs.screen == ScreenKind.CITY:
            opened_raw = (after_obs.city_screen.name or "").strip().lower() if after_obs.city_screen else ""
            opened_clean = opened_raw.replace("?", "")
            target_low = city_name.strip().lower()
            target_clean = target_low.replace("?", "")
            sim = difflib.SequenceMatcher(None, opened_clean, target_clean).ratio() if (opened_clean and target_clean) else 1.0
            name_ok = (
                not opened_clean
                or opened_clean == target_clean
                or target_clean in opened_clean
                or opened_clean in target_clean
                or sim >= 0.55
            )
            if name_ok:
                self._failed_switch_turn.pop(city_name, None)
                if for_buy:
                    self.pending_city_buy = True
                    self._pending_buy_target_name = city_name
                else:
                    self.pending_city_change = True
            else:
                self._failed_switch_turn[city_name] = self.belief.turns_observed
        else:
            self._failed_switch_turn[city_name] = self.belief.turns_observed
        return ActionResult(
            action=f"open_city:{city_name}",
            status=ActionStatus.VERIFIED if after_obs.screen == ScreenKind.CITY else ActionStatus.UNCHANGED,
            before_screen=obs.screen,
            after_screen=after_obs.screen,
            elapsed_s=self.clock() - t0,
            reason=f"click_tile:{col},{row}",
        )

    def _maybe_empire_actions(
        self,
        img: Image.Image,
        obs: VisionObservation,
        t0: float,
    ) -> Optional[ActionResult]:
        """Pure-vision empire management: F1/F6 sync, city switches, rush-buys, revolutions & sliders."""
        if self.send_key_mods is None or self.send_click is None:
            return None
        turn = self.belief.turns_observed
        if self.has_disorder and turn - self.last_disorder_turn >= 12:
            self.has_disorder = False

        # 0. Complete any queued city production switch or rush-buy identified by F1 City Status
        if self.pending_switch_city is not None:
            target_city = self.pending_switch_city
            self.pending_switch_city = None
            return self._open_city_for_switch(img, obs, target_city, t0, for_buy=False)
        if self.pending_buy_city is not None:
            target_city = self.pending_buy_city
            self.pending_buy_city = None
            return self._open_city_for_switch(img, obs, target_city, t0, for_buy=True)

        # 0-space. Actively open WORLD -> SpaceShips once our ship is ready to launch
        # so we never wait passively if Civ I didn't auto-pop the Spaceship screen!
        if self._apollo_completed and not self.agent.spaceship_launched and turn - self._last_spaceship_check_turn >= 4:
            sub = self._ss_subparts_picked
            parts = self.agent.spaceship_parts_built
            total_parts = sum(parts.values())
            ship_launchable = (
                (
                    sub.get("Propulsion", 0) >= 1
                    and sub.get("Fuel", 0) >= 1
                    and sub.get("Habitation", 0) >= 1
                    and sub.get("Life Support", 0) >= 1
                    and sub.get("Solar Panel", 0) >= 1
                    and parts.get("SS Structural", 0) >= 6
                )
                or total_parts >= 11
                or (self.belief.year is not None and self.belief.year >= 2040 and total_parts >= 6)
                or (self.spaceship_screens_seen == 0 and self.belief.year is not None and self.belief.year >= 1950)
            )
            if ship_launchable:
                self._last_spaceship_check_turn = turn
                sp_img = self._open_top_menu(img, "w", "SpaceShips")
                if sp_img is not None:
                    after_obs = observe_frame(sp_img, captured_at=self.clock())
                    # WORLD -> SpaceShips opens a civ-picker popup ("Romans", "Aztecs", ...) first!
                    # Click "Roman" (or press Enter) instead of letting _handle_popup cancel with Space!
                    if after_obs.screen == ScreenKind.POPUP:
                        pf_sp = _PixelFrame(sp_img)
                        rom_hit = menus.find_text(pf_sp, "Roman", x0=20, x1=310, y0=10, y1=190)
                        sig_sp = self._frame_sig(sp_img)
                        if rom_hit is not None and self.send_click is not None:
                            self.send_click(rom_hit[1] + 8, rom_hit[0] + 3)
                        else:
                            self.send_key("enter")
                        _, sp_img2 = self._wait_for_change(sig_sp, timeout_s=1.0)
                        self.sleep(0.25)
                        sp_img = self.capture()
                        after_obs = observe_frame(sp_img, captured_at=self.clock())
                    self.belief.update(after_obs)
                    return ActionResult(
                        action="open_world_spaceships",
                        status=ActionStatus.VERIFIED if after_obs.screen == ScreenKind.SPACESHIP else ActionStatus.HANDOFF,
                        before_screen=obs.screen,
                        after_screen=after_obs.screen,
                        elapsed_s=self.clock() - t0,
                        reason=f"check_launch:parts={total_parts}",
                    )

        # 0a. Periodic F6 Science Report sync (immediate on mid-game checkpoint resume, else every 16 turns)
        resumed_midgame = self.belief.year is not None and self.belief.year > -3500
        if (turn >= 8 or resumed_midgame) and turn - self.last_f6_sync_turn >= 16:
            sig = self._frame_sig(img)
            self.send_key("f6")
            changed, after = self._wait_for_change(sig, timeout_s=0.8)
            after_obs = observe_frame(after, captured_at=self.clock())
            if after_obs.screen == ScreenKind.ADVISOR_F6:
                self.last_f6_sync_turn = turn
            else:
                # Retry in 2 turns if Civ I swallowed the hotkey
                self.last_f6_sync_turn = turn - 14
            return ActionResult(
                action="open_f6_science",
                status=ActionStatus.VERIFIED if after_obs.screen == ScreenKind.ADVISOR_F6 else ActionStatus.UNCHANGED,
                before_screen=obs.screen,
                after_screen=after_obs.screen,
                elapsed_s=self.clock() - t0,
            )

        # 0b. Periodic F1 City Status review (immediate on mid-game resume, else every 4-6 turns)
        f1_interval = 4 if "Space Flight" in self.belief.known_techs else 6
        if (turn >= 5 or resumed_midgame) and turn - self.last_f1_sync_turn >= f1_interval:
            sig = self._frame_sig(img)
            self.send_key("f1")
            changed, after = self._wait_for_change(sig, timeout_s=0.8)
            after_obs = observe_frame(after, captured_at=self.clock())
            if after_obs.screen == ScreenKind.ADVISOR_F1:
                self.last_f1_sync_turn = turn
            else:
                # Retry in 1 turn if Civ I swallowed the hotkey
                self.last_f1_sync_turn = turn - max(0, f1_interval - 1)
            return ActionResult(
                action="open_f1_cities",
                status=ActionStatus.VERIFIED if after_obs.screen == ScreenKind.ADVISOR_F1 else ActionStatus.UNCHANGED,
                before_screen=obs.screen,
                after_screen=after_obs.screen,
                elapsed_s=self.clock() - t0,
            )

        # 1. Revolution toward Monarchy -> Republic -> Democracy
        want_gov = self._desired_government_upgrade()
        if want_gov is not None and turn - self.last_revolution_turn >= 15:
            self.last_revolution_turn = turn
            dlg = self._open_game_menu(img, "REVOLUTION")
            if dlg is not None:
                ok = self._select_dialog_row_by_text(dlg, "Yes, we need")
                after = self.capture()
                after_obs = observe_frame(after, captured_at=self.clock())
                self.belief.update(after_obs)
                return ActionResult(
                    action=f"revolution:toward:{want_gov}",
                    status=ActionStatus.VERIFIED if ok else ActionStatus.FAILED,
                    before_screen=obs.screen,
                    after_screen=after_obs.screen,
                    elapsed_s=self.clock() - t0,
                    reason=f"upgrade_from:{self.belief.government}",
                )

        # 2. Dynamic Tax / Luxury slider adjustment (fixes legacy tax-rate ratchet!)
        # Allow a 1-turn emergency cooldown on active Civil Disorder OR bankruptcy danger (<35g)
        # so treasury NEVER drops to 0g and triggers Civ I building auto-sell!
        panel = obs.panel
        space_techs_done_now = {"Space Flight", "Plastics", "Robotics"}.issubset(self.belief.known_techs)
        max_lux_now = 40 if space_techs_done_now else 30
        rate_ready = panel is not None and (
            (turn - self.last_rate_adjust_turn >= 4)
            or (
                self.has_disorder
                and panel.lux_rate is not None
                and panel.lux_rate < max_lux_now
                and turn > self.last_rate_adjust_turn
            )
            or (
                panel.gold is not None
                and panel.gold < 35
                and panel.tax_rate is not None
                and panel.tax_rate < 70
                and turn > self.last_rate_adjust_turn
            )
        )
        if rate_ready:
            num_cities = max(len(self.belief.cities), self.agent.cities_founded_est, 1)
            space_techs_done = {"Space Flight", "Plastics", "Robotics"}.issubset(self.belief.known_techs)
            apollo_in_prog = any(c.current_production == "Apollo Program" for c in self.belief.cities.values())
            adj, reason = choose_rate_adjustment(
                gold=panel.gold,
                tax_rate=panel.tax_rate,
                lux_rate=panel.lux_rate,
                science_rate=panel.science_rate,
                num_cities=num_cities,
                has_disorder=self.has_disorder,
                space_techs_complete=space_techs_done,
                apollo_in_progress=apollo_in_prog,
            )
            if adj is not None:
                rate_kind, target_pct = adj
                self.last_rate_adjust_turn = turn
                menu_label = "Tax Rate" if rate_kind == "tax" else "Luxuries Rate"
                row_needle = f"{target_pct}% Tax" if rate_kind == "tax" else f"{target_pct}% Luxuries"
                dlg = self._open_game_menu(img, menu_label)
                if dlg is not None:
                    ok = self._select_dialog_row_by_text(dlg, row_needle)
                    after = self.capture()
                    after_obs = observe_frame(after, captured_at=self.clock())
                    self.belief.update(after_obs)
                    return ActionResult(
                        action=f"rate:{rate_kind}:{target_pct}",
                        status=ActionStatus.VERIFIED if ok else ActionStatus.FAILED,
                        before_screen=obs.screen,
                        after_screen=after_obs.screen,
                        elapsed_s=self.clock() - t0,
                        reason=reason,
                    )
        return None

    @staticmethod
    def _find_palace_choice_xy(img: Image.Image) -> Optional[tuple[int, int]]:
        """Find a clickable yellow Palace section letter (e.g. 3/4/5/A/B/C) in y=120..190."""
        arr = np.asarray(normalize_frame(img))
        band = arr[120:190, :, :]
        ymask = (band[:, :, 0] > 210) & (band[:, :, 1] > 210) & (band[:, :, 2] < 100)
        ys, xs = np.where(ymask)
        if len(xs) < 6:
            return None
        # Pick the first yellow letter cluster near the leftmost/center yellow pixel
        # (use the pixel closest to x=160 so we click the central palace keep first!)
        order = np.argsort(np.abs(xs - 160))
        seed_x = int(xs[order[0]])
        seed_y = int(ys[order[0]]) + 120
        near = (np.abs(xs - seed_x) <= 8) & (np.abs((ys + 120) - seed_y) <= 8)
        cx = int(np.mean(xs[near]))
        cy = int(np.mean(ys[near] + 120))
        return cx, cy

    def _handle_popup(self, img: Image.Image, obs: VisionObservation, t0: float) -> ActionResult:
        pf = _PixelFrame(img)
        sig = self._frame_sig(img)
        if sig == self.last_popup_sig:
            self.popup_stall_count += 1
        else:
            self.last_popup_sig = sig
            self.popup_stall_count = 0
        if self.popup_stall_count >= self.max_stall_steps:
            raise ControllerStop("popup_stall")

        # Cancel Unknown City or dangerous Save/Load/Quit popups with Escape;
        # handle Palace improvement screens interactively (Esc is ignored there!);
        # also scan popup text for Civil Disorder and discovered key technologies.
        is_danger = False
        is_palace_section = False
        is_palace_style = False
        ss_subpart_choice: Optional[tuple[str, int]] = None
        if menus.unknown_city_dialog(pf) is not None:
            is_danger = True
        else:
            all_text_parts: list[str] = []
            for ink in (menus.INK, (235, 235, 235), (255, 255, 255)):
                for _, _, text in menus.rows(pf, x0=30, x1=312, y0=0, y1=186, ink=ink):
                    all_text_parts.append(text)
            joined = " ".join(all_text_parts)
            low = joined.lower()
            if any(word in low for word in DANGER_PHRASES):
                is_danger = True
            elif "propulsion" in low and "fuel" in low:
                # Civ I SS Component subpart menu: alternate Propulsion (row 0) & Fuel (row 1)
                # so Fuel hits 100% immediately!
                if self._ss_subparts_picked["Propulsion"] <= self._ss_subparts_picked["Fuel"]:
                    ss_subpart_choice = ("Propulsion", 0)
                else:
                    ss_subpart_choice = ("Fuel", 1)
            elif "habitation" in low and ("life support" in low or "solar" in low):
                # Civ I SS Module subpart menu: pick least-built of Habitation (0),
                # Life Support (1), Solar Panel (2) so Support & Energy hit 100%!
                mod_opts = [("Habitation", 0), ("Life Support", 1), ("Solar Panel", 2)]
                ss_subpart_choice = min(mod_opts, key=lambda pair: self._ss_subparts_picked[pair[0]])
            elif "select new section" in low or "architecture" in low or "architectural" in low or ("style" in low and "palace" in low):
                is_palace_style = True
            elif "section" in low and "improve" in low:
                is_palace_section = True
            if "isorder" in low or "riot" in low:
                self.has_disorder = True
                self.last_disorder_turn = self.belief.turns_observed
            if (
                "apollo program" in low
                and ("builds" in low or "built" in low or "completed" in low or "finished" in low)
                and "building" not in low
                and "nearly" not in low
                and "almost" not in low
                and "start" not in low
            ):
                self._apollo_completed = True
            # Only credit technologies discovered by OUR civilization (never rival "Aztecs discover Space Flight!")
            is_ours = ("roman" in low) or ("our " in low) or ("your " in low)
            if is_ours:
                for tech in KEY_TECH_WATCH:
                    if tech.lower() in low and (
                        "discover" in low
                        or "learn" in low
                        or "wise men" in low
                        or "scientists" in low
                        or "advance" in low
                    ):
                        self.belief.known_techs.add(tech)

        action_name = "popup:space"
        if is_danger:
            key = "esc"
            action_name = "popup:esc"
            self.send_key(key)
        elif ss_subpart_choice is not None:
            sub_name, sub_idx = ss_subpart_choice
            action_name = f"spaceship_subpart:{sub_name}"
            hit = menus.find_text(pf, sub_name, x0=20, x1=310, y0=10, y1=190)
            if hit is not None and self.send_click is not None:
                self.send_click(hit[1] + 8, hit[0] + 3)
                changed_sub, _ = self._wait_for_change(sig, timeout_s=0.6)
                if not changed_sub:
                    for _ in range(sub_idx):
                        self.send_key("down")
                        self.sleep(0.10)
                    self.send_key("enter")
            else:
                for _ in range(sub_idx):
                    self.send_key("down")
                    self.sleep(0.10)
                self.send_key("enter")
            self._ss_subparts_picked[sub_name] = self._ss_subparts_picked.get(sub_name, 0) + 1
            if sub_name in ("Propulsion", "Fuel"):
                self._last_subpart_turn["SS Component"] = self.belief.turns_observed
                self.agent.spaceship_parts_built["SS Component"] = max(
                    self.agent.spaceship_parts_built.get("SS Component", 0),
                    self._ss_subparts_picked["Propulsion"] + self._ss_subparts_picked["Fuel"],
                )
            else:
                self._last_subpart_turn["SS Module"] = self.belief.turns_observed
                self.agent.spaceship_parts_built["SS Module"] = max(
                    self.agent.spaceship_parts_built.get("SS Module", 0),
                    self._ss_subparts_picked["Habitation"]
                    + self._ss_subparts_picked["Life Support"]
                    + self._ss_subparts_picked["Solar Panel"],
                )
        elif is_palace_section:
            xy = self._find_palace_choice_xy(img)
            if xy is not None and self.send_click is not None and self.popup_stall_count == 0:
                action_name = f"palace:click:{xy[0]},{xy[1]}"
                self.send_click(xy[0], xy[1])
            else:
                palace_keys = ("4", "b", "3", "5", "a", "c", "2", "6", "1", "7", "space", "enter")
                key = palace_keys[self.popup_stall_count % len(palace_keys)]
                action_name = f"palace:key:{key}"
                self.send_key(key)
        elif is_palace_style:
            style_keys = ("1", "2", "3", "enter", "space")
            key = style_keys[self.popup_stall_count % len(style_keys)]
            action_name = f"palace:style:{key}"
            self.send_key(key)
        else:
            fallback_keys = ("space", "enter", "esc", "1", "4", "b")
            key = fallback_keys[self.popup_stall_count % len(fallback_keys)]
            action_name = f"popup:{key}"
            self.send_key(key)

        changed, after = self._wait_for_change(sig, timeout_s=0.8)
        if changed:
            self.popup_stall_count = 0
            self.last_popup_sig = None
        after_obs = observe_frame(after, captured_at=self.clock())
        self.belief.update(after_obs)
        return ActionResult(
            action=action_name,
            status=ActionStatus.VERIFIED if changed else ActionStatus.UNCHANGED,
            before_screen=obs.screen,
            after_screen=after_obs.screen,
            elapsed_s=self.clock() - t0,
        )

    def _handle_map(self, img: Image.Image, obs: VisionObservation, t0: float) -> ActionResult:
        panel = obs.panel
        if panel is None:
            self.sleep(0.08)
            return ActionResult("map_panel_missing", ActionStatus.UNCHANGED, obs.screen, obs.screen, self.clock() - t0)

        # Waiting for rival AI turns (no active unit, no end-of-turn prompt):
        # NEVER send F1/F6/Alt+G empire hotkeys while the AI is mid-turn (Civ I ignores them!).
        if not panel.end_of_turn and panel.active_unit is None:
            sig = self._frame_sig(img)
            self.idle_map_streak += 1
            if sig == self.last_frame_sig:
                self.stall_count += 1
            else:
                self.last_frame_sig = sig
                self.stall_count = 1
            if self.stall_count >= 120 or self.idle_map_streak >= 300:
                raise ControllerStop("map_idle_stall")
            if self.idle_map_streak % 15 == 0:
                # Safe space probe every ~2.2s clears any compact undetected map toast
                self.send_key("space")
                self._wait_for_change(sig, timeout_s=0.4)
                return ActionResult("map_idle_probe_space", ActionStatus.HANDOFF, obs.screen, obs.screen, self.clock() - t0)
            self.sleep(0.15)
            return ActionResult("wait_ai_turns", ActionStatus.HANDOFF, obs.screen, obs.screen, self.clock() - t0)
        self.stall_count = 0
        self.idle_map_streak = 0

        # Empire management (F1/F6, city switches, rush-buys, revolutions & sliders) ONLY on our turn!
        empire_res = self._maybe_empire_actions(img, obs, t0)
        if empire_res is not None:
            return empire_res

        # End of turn: press Enter and wait for turn processing
        if panel.end_of_turn:
            self.agent.blocked_dirs.clear()
            self.agent.blocked_orders.clear()
            self._last_unit_turn_key = None
            self._same_unit_steps = 0
            self._unit_identity_turn_key = None
            self._unit_identity_steps = 0
            sig = self._frame_sig(img)
            self.send_key("enter")
            changed, after = self._wait_for_change(sig, timeout_s=1.2)
            after_obs = observe_frame(after, captured_at=self.clock())
            self.belief.update(after_obs)
            return ActionResult(
                action="end_turn",
                status=ActionStatus.VERIFIED if changed else ActionStatus.HANDOFF,
                before_screen=obs.screen,
                after_screen=after_obs.screen,
                elapsed_s=self.clock() - t0,
            )

        # Active unit ready! Scan 15x12 viewport tiles purely from pixels.
        tiles = scan_viewport_tiles(img)
        unit_col, unit_row = 7, 6
        # Catch Civ I's ~250 ms unit blink across up to 3 short frames
        img_b = img
        for _ in range(3):
            self.sleep(0.08)
            img_b = self.capture()
            blink = locate_blinking_unit(img, img_b)
            if blink is not None:
                unit_col, unit_row = blink
                break

        num_cities = max(len(self.belief.cities), self.agent.cities_founded_est)
        if panel.active_unit.home_city and num_cities == 0:
            num_cities = 1

        before_unit = panel.active_unit
        before_unit_sig = (
            before_unit.unit_type,
            before_unit.home_city,
            before_unit.moves,
            before_unit.terrain,
            before_unit.improvements,
        )
        before_vp = obs.minimap.viewport_box if obs.minimap else None
        before_exp = obs.minimap.explored_pixels if obs.minimap else None

        unit_turn_key = (panel.year, before_unit_sig)
        if unit_turn_key == self._last_unit_turn_key:
            self._same_unit_steps += 1
        else:
            self._last_unit_turn_key = unit_turn_key
            self._same_unit_steps = 0

        # Track same unit identity across terrain changes on the SAME turn (guards against
        # 0-movement-cost infinite Railroad oscillation where terrain alternates every step!)
        unit_id_key = (panel.year, before_unit.unit_type, before_unit.home_city)
        if unit_id_key == self._unit_identity_turn_key:
            self._unit_identity_steps += 1
        else:
            self._unit_identity_turn_key = unit_id_key
            self._unit_identity_steps = 0

        # Ironclad anti-loop guard: if the exact same unit stays unchanged on the same
        # turn for >= 8 consecutive steps OR moves >= 6 times on the same turn (Railroad loop),
        # skip its turn cleanly with Space so it never stalls!
        if self._same_unit_steps >= 8 or self._unit_identity_steps >= 6:
            self.agent.blocked_dirs.clear()
            self.agent.blocked_orders.clear()
            stuck_reason = "railroad_turn_step_cap" if self._unit_identity_steps >= 6 else "same_unit_stuck_guard"
            self._same_unit_steps = 0
            self._unit_identity_steps = 0
            self.send_key("space")
            self.sleep(0.12)
            after = self.capture()
            after_obs = observe_frame(after, captured_at=self.clock())
            self.belief.update(after_obs)
            return ActionResult(
                action=f"unit:{before_unit.unit_type}:space",
                status=ActionStatus.VERIFIED,
                before_screen=obs.screen,
                after_screen=after_obs.screen,
                elapsed_s=self.clock() - t0,
                reason=stuck_reason,
            )

        key, reason = choose_unit_action(
            unit_type=before_unit.unit_type,
            terrain=before_unit.terrain,
            improvements=before_unit.improvements,
            home_city=before_unit.home_city,
            num_cities=num_cities,
            turn=self.belief.turns_observed,
            visible_tiles=tiles,
            unit_col=unit_col,
            unit_row=unit_row,
            known_techs=self.belief.known_techs,
            state=self.agent,
        )

        if key == "D":
            # Use Alt+O -> Disband Unit (100% reliable in PostMessageW background mode,
            # unlike lshift+d which DOSBox drops!)
            if self.send_key_mods is not None and self.send_click is not None:
                disbanded = self._open_orders_menu(img_b, "Disband")
                if disbanded is None:
                    self.send_key("s")
            else:
                self.send_key("s")
        else:
            self.send_key(key)
        # Blink-proof verification: wait briefly for game state (screen, active unit,
        # moves, terrain, or real viewport shift) to actually change — never treat
        # unit blink pixels or +-1..3 px minimap blink noise as a verified move!
        moved = False
        after = img_b
        after_obs = obs
        on_railroad = "Railroad" in before_unit.improvements
        deadline = self.clock() + (1.0 if key == "b" else 0.55)
        while True:
            self.sleep(0.06)
            after = self.capture()
            after_obs = observe_frame(after, captured_at=self.clock())
            if after_obs.screen != ScreenKind.MAP:
                moved = True
                break
            ap = after_obs.panel
            if ap is None or ap.end_of_turn or ap.active_unit is None:
                moved = True
                break
            au = ap.active_unit
            after_unit_sig = (au.unit_type, au.home_city, au.moves, au.terrain, au.improvements)
            after_vp = after_obs.minimap.viewport_box if after_obs.minimap else None
            after_exp = after_obs.minimap.explored_pixels if after_obs.minimap else None
            exp_delta = (
                abs(after_exp - before_exp)
                if (after_exp is not None and before_exp is not None)
                else 0
            )
            vp_shifted = (
                before_vp is not None
                and after_vp is not None
                and (after_vp[0] != before_vp[0] or after_vp[1] != before_vp[1])
                and (after_vp[2] - after_vp[0]) == (before_vp[2] - before_vp[0])
                and (after_vp[3] - after_vp[1]) == (before_vp[3] - before_vp[1])
            )
            if (
                after_unit_sig != before_unit_sig
                or vp_shifted
                or (on_railroad and exp_delta >= 4)
            ):
                moved = True
                break
            if self.clock() >= deadline:
                break

        if (not moved or after_obs.screen == ScreenKind.POPUP or self._same_unit_steps >= 3) and key in KEY_TO_DIR:
            # Blocked by ocean/edge OR rejected by a Zone-of-Control / warning popup!
            self.agent.blocked_dirs.add(KEY_TO_DIR[key])
            if not moved and len(self.agent.blocked_dirs) >= 8:
                # Completely boxed in (e.g. 1-tile island): skip turn cleanly
                self.agent.blocked_dirs.clear()
                self.send_key("space")
                self.sleep(0.10)
                after = self.capture()
                after_obs = observe_frame(after, captured_at=self.clock())
        elif (not moved or after_obs.screen == ScreenKind.POPUP) and key in ("b", "r", "i", "m", "f", "s", "D"):
            # Illegal/no-op order OR Civ I warning popup (e.g. "Water needed for irrigation",
            # River road without Bridge Building, unbuildable tile for "b"): blacklist this
            # order on this tile so we immediately try another order or walk off on the next step!
            # Only skip the turn with "space" when a passive wait/disband key fails.
            self.agent.blocked_orders.add(key)
            if not moved and key in ("f", "s", "D"):
                self.send_key("space")
                self.sleep(0.10)
                after = self.capture()
                after_obs = observe_frame(after, captured_at=self.clock())
        elif moved:
            self.agent.blocked_dirs.clear()
            self.agent.blocked_orders.clear()

        self.belief.update(after_obs)
        return ActionResult(
            action=f"unit:{before_unit.unit_type}:{key}",
            status=ActionStatus.VERIFIED if moved else ActionStatus.UNCHANGED,
            before_screen=obs.screen,
            after_screen=after_obs.screen,
            elapsed_s=self.clock() - t0,
            reason=reason,
        )
