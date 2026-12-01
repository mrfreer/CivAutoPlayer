"""Pure-vision UI State Machine Controller for Civilization I (DOSBox).

Architectural invariants (enforced by test_architecture_boundaries.py):
- Zero imports of ``gamestate`` or ``terrain`` (100% pure vision-only!).
- Explicit ``ScreenKind`` dispatch table (no 155-attribute God Object).
- Event-driven change polling (40 ms cadence) instead of long fixed sleeps.
- Bounded consecutive-error budget and stall stops (never spins infinitely).
- Every action returns a typed ``ActionResult``.
"""
from __future__ import annotations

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
from civ_strategy.civ1_rules import GOVERNMENT_ORDER_SCIENCE
from civ_world.belief import CityBelief, WorldBelief

CHANGE_BUTTON = (247, 110)

KEY_TO_DIR = {v: k for k, v in DIR_TO_KEY.items()}
DANGER_PHRASES = ("quit", "retire", "save game", "load a game", "save to disk", "escape to cancel", "drive contains")
KEY_TECH_WATCH = ("Monarchy", "The Republic", "Democracy", "Railroad", "Space Flight", "Plastics", "Superconductor")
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
        self.last_frame_sig: Optional[bytes] = None
        self.last_popup_sig: Optional[bytes] = None
        self.popup_stall_count: int = 0
        self.last_action: Optional[ActionResult] = None
        self.steps_taken = 0
        self.transition_since: Optional[float] = None
        self.has_disorder: bool = False
        self.last_disorder_turn: int = -99
        self.last_rate_adjust_turn: int = -99
        self.last_revolution_turn: int = -99
        self.last_f1_sync_turn: int = -99
        self.last_f6_sync_turn: int = -99
        self.pending_city_change: bool = False
        self.pending_switch_city: Optional[str] = None
        self.options_configured: bool = False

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

        if screen in (ScreenKind.DEFEAT, ScreenKind.VICTORY):
            return ActionResult(
                action="terminal_observed",
                status=ActionStatus.VERIFIED,
                before_screen=screen,
                after_screen=screen,
                elapsed_s=self.clock() - t0,
                reason=screen.value,
            )

        if screen == ScreenKind.TRANSITION:
            if self.transition_since is None:
                self.transition_since = t0
            elif t0 - self.transition_since > 6.0:
                raise ControllerStop("transition_timeout")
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
            if self.pending_city_change and self.send_click is not None:
                self.pending_city_change = False
                sig = self._frame_sig(img)
                self.send_click(*CHANGE_BUTTON)
                changed, after = self._wait_for_change(sig, timeout_s=0.9)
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
        if parsed is None or not parsed[1]:
            return ActionResult("production_empty", ActionStatus.UNCHANGED, obs.screen, obs.screen, self.clock() - t0)
        city_name, items = parsed
        city_name = (city_name or "Capital").strip().title()
        names = [n for n, _, _ in items]
        city_belief = self.belief.cities.get(city_name)
        city_size = city_belief.size if (city_belief and city_belief.size) else 2
        num_cities = max(len(self.belief.cities), self.agent.cities_founded_est, 1)

        pick, reason = choose_production(
            city_name,
            names,
            city_size=city_size,
            num_cities=num_cities,
            is_capital=(num_cities == 1),
            known_techs=self.belief.known_techs,
            state=self.agent,
        )
        ok = self._select_menu_item(img, items, pick, reader=production.read_menu)
        if ok:
            entry = self.belief.cities.setdefault(city_name, CityBelief(name=city_name))
            entry.current_production = pick
            if pick == "Settlers":
                self.agent.settlers_built += 1
            elif pick in ("Militia", "Phalanx", "Musketeers", "Riflemen", "Mech. Inf."):
                self.agent.defenders_built_by_city[city_name] = (
                    self.agent.defenders_built_by_city.get(city_name, 0) + 1
                )
            elif pick in self.agent.spaceship_parts_built:
                self.agent.spaceship_parts_built[pick] += 1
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
        pick, reason = choose_government(names)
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
            # 3-way verified agreement: top-1 picture tech == unique candidate in printed
            # manual page range == unique matching answer among on-screen choices.
            cands = assessment.get("page_option_candidates") or []
            matches = assessment.get("matching_answers") or []
            if (
                assessment.get("page_range") is not None
                and len(cands) == 1
                and cands[0] == assessment.get("technology")
                and len(matches) == 1
            ):
                pick = matches[0]
                reason = "three_way_page_picture_answer_agree"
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

    def _open_game_menu(self, img: Image.Image, label: str) -> Optional[Image.Image]:
        """Open GAME menu via Alt+G and click ``label``; returns new frame or None."""
        if self.send_key_mods is None or self.send_click is None:
            return None
        sig = self._frame_sig(img)
        self.send_key_mods("g", ["alt"])
        changed, menu_img = self._wait_for_change(sig, timeout_s=0.6)
        if not changed:
            return None
        pf = _PixelFrame(menu_img)
        hit = menus.find_text(pf, label, x0=0, x1=150, y0=8, y1=160)
        if hit is None:
            self.send_key("esc")
            return None
        sig2 = self._frame_sig(menu_img)
        self.send_click(hit[1], hit[0] + 3)
        changed2, dialog_img = self._wait_for_change(sig2, timeout_s=0.8)
        return dialog_img if changed2 else None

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
                    # Wait to leave Monarchy for Republic until we have 3+ cities (or turn 120)
                    # so 1-food Settlers and free unit upkeep accelerate early expansion!
                    if gov == "Republic" and cur == "Monarchy" and num_cities < 3 and self.belief.turns_observed < 120:
                        continue
                    return gov
        return None

    def _handle_advisor_f1(self, img: Image.Image, obs: VisionObservation, t0: float) -> ActionResult:
        """Read all cities from F1 City Status; click any city needing a build switch."""
        status = decode_f1_city_status(img)
        switch_target = None
        switch_reason = ""
        summary_parts: list[str] = []
        if status is not None:
            if status.government:
                self.belief.government = status.government
            single_city_size = (
                pop_to_city_size(self.belief.population_people)
                if len(status.cities) == 1 and self.belief.population_people
                else None
            )
            for row in status.cities:
                entry = self.belief.cities.setdefault(row.name, CityBelief(name=row.name))
                if single_city_size is not None:
                    entry.size = single_city_size
                elif row.size is not None and (entry.size is None or row.size > entry.size):
                    entry.size = row.size
                if row.production is not None:
                    entry.current_production = row.production
                entry.last_seen_year = self.belief.year
                summary_parts.append(f"{row.name}:{entry.size or '?'}:{row.production or '?'}")
            num_cities = max(len(status.cities), len(self.belief.cities))
            for row in status.cities:
                entry = self.belief.cities.get(row.name)
                eff_size = (entry.size if entry and entry.size else None) or row.size or 1
                want_switch, why = should_switch_production(
                    row.name,
                    row.production,
                    city_size=eff_size,
                    num_cities=num_cities,
                    shields=row.shields,
                    cost=row.cost,
                    turn=self.belief.turns_observed,
                    known_techs=self.belief.known_techs,
                    state=self.agent,
                )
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
            self.pending_switch_city = switch_target.name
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
        """Handle Civ I's Spaceship screen: launch once flight-ready, else close preview."""
        pf = _PixelFrame(img)
        parts = self.agent.spaceship_parts_built
        ready_to_launch = (
            parts.get("SS Structural", 0) >= 15
            and parts.get("SS Component", 0) >= 2
            and parts.get("SS Module", 0) >= 3
        )
        sig = self._frame_sig(img)
        if ready_to_launch and self.send_click is not None:
            for ink in ((235, 235, 235), (255, 255, 255), (255, 255, 85), menus.INK):
                hit = menus.find_text(pf, "LAUNCH", x0=0, x1=318, y0=120, y1=198, ink=ink)
                if hit is not None:
                    self.send_click(hit[1] + 12, hit[0] + 3)
                    changed, after = self._wait_for_change(sig, timeout_s=1.0)
                    after_obs = observe_frame(after, captured_at=self.clock())
                    self.belief.update(after_obs)
                    return ActionResult(
                        action="spaceship:launch",
                        status=ActionStatus.VERIFIED if changed else ActionStatus.UNCHANGED,
                        before_screen=obs.screen,
                        after_screen=after_obs.screen,
                        elapsed_s=self.clock() - t0,
                        reason="spaceship_ready_launch",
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
        )

    def _handle_advisor_f6(self, img: Image.Image, obs: VisionObservation, t0: float) -> ActionResult:
        """Sync exact known technologies & government title from F6 Science Report."""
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
            self.type_text(city_name)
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

        if vis_cities:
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
        if after_obs.screen == ScreenKind.CITY:
            self.pending_city_change = True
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
        """Pure-vision empire management: F1/F6 sync, city switches, revolutions & sliders."""
        if self.send_key_mods is None or self.send_click is None:
            return None
        turn = self.belief.turns_observed
        if self.has_disorder and turn - self.last_disorder_turn >= 6:
            self.has_disorder = False

        # 0. Complete any queued city production switch identified by F1 City Status
        if self.pending_switch_city is not None:
            target_city = self.pending_switch_city
            self.pending_switch_city = None
            return self._open_city_for_switch(img, obs, target_city, t0)

        # 0a. Periodic F6 Science Report sync (every 12 turns once empire exists)
        if turn >= 8 and turn - self.last_f6_sync_turn >= 12:
            self.last_f6_sync_turn = turn
            sig = self._frame_sig(img)
            self.send_key("f6")
            changed, after = self._wait_for_change(sig, timeout_s=0.8)
            after_obs = observe_frame(after, captured_at=self.clock())
            return ActionResult(
                action="open_f6_science",
                status=ActionStatus.VERIFIED if changed else ActionStatus.UNCHANGED,
                before_screen=obs.screen,
                after_screen=after_obs.screen,
                elapsed_s=self.clock() - t0,
            )

        # 0b. Periodic F1 City Status review (every 8 turns; every 4 turns during Space Race!)
        f1_interval = 4 if "Space Flight" in self.belief.known_techs else 8
        if turn >= 5 and turn - self.last_f1_sync_turn >= f1_interval:
            self.last_f1_sync_turn = turn
            sig = self._frame_sig(img)
            self.send_key("f1")
            changed, after = self._wait_for_change(sig, timeout_s=0.8)
            after_obs = observe_frame(after, captured_at=self.clock())
            return ActionResult(
                action="open_f1_cities",
                status=ActionStatus.VERIFIED if changed else ActionStatus.UNCHANGED,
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
        panel = obs.panel
        if panel is not None and (self.has_disorder or turn - self.last_rate_adjust_turn >= 4):
            num_cities = max(len(self.belief.cities), self.agent.cities_founded_est, 1)
            adj, reason = choose_rate_adjustment(
                gold=panel.gold,
                tax_rate=panel.tax_rate,
                lux_rate=panel.lux_rate,
                science_rate=panel.science_rate,
                num_cities=num_cities,
                has_disorder=self.has_disorder,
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
            elif "select new section" in low or "architecture" in low or "architectural" in low or ("style" in low and "palace" in low):
                is_palace_style = True
            elif "section" in low and "improve" in low:
                is_palace_section = True
            if "isorder" in low or "riot" in low:
                self.has_disorder = True
                self.last_disorder_turn = self.belief.turns_observed
            for tech in KEY_TECH_WATCH:
                if tech.lower() in low and ("discover" in low or "learn" in low or "wise men" in low or "advance" in low):
                    self.belief.known_techs.add(tech)

        action_name = "popup:space"
        if is_danger:
            key = "esc"
            action_name = "popup:esc"
            self.send_key(key)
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

        # Empire management (revolutions & dynamic rates) when map is idle/playable
        empire_res = self._maybe_empire_actions(img, obs, t0)
        if empire_res is not None:
            return empire_res

        # End of turn: press Enter and wait for turn processing
        if panel.end_of_turn:
            self.agent.blocked_dirs.clear()
            self.agent.blocked_orders.clear()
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

        # Waiting for rival AI turns (no active unit, no end-of-turn prompt)
        if panel.active_unit is None:
            sig = self._frame_sig(img)
            if sig == self.last_frame_sig:
                self.stall_count += 1
            else:
                self.last_frame_sig = sig
                self.stall_count = 1
            if self.stall_count >= 120:
                raise ControllerStop("map_idle_stall")
            if self.stall_count in (40, 80):
                self.send_key("space")
                self._wait_for_change(sig, timeout_s=0.4)
                return ActionResult("map_idle_probe_space", ActionStatus.HANDOFF, obs.screen, obs.screen, self.clock() - t0)
            self.sleep(0.08)
            return ActionResult("wait_ai_turns", ActionStatus.HANDOFF, obs.screen, obs.screen, self.clock() - t0)
        self.stall_count = 0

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

        key, reason = choose_unit_action(
            unit_type=before_unit.unit_type,
            terrain=before_unit.terrain,
            improvements=before_unit.improvements,
            home_city=before_unit.home_city,
            num_cities=num_cities,
            visible_tiles=tiles,
            unit_col=unit_col,
            unit_row=unit_row,
            known_techs=self.belief.known_techs,
            state=self.agent,
        )

        self.send_key(key)
        # Blink-proof verification: wait briefly for game state (screen, active unit,
        # moves, terrain, viewport, or explored minimap) to actually change — never
        # treat unit blink pixels alone as a verified move!
        moved = False
        after = img_b
        after_obs = obs
        deadline = self.clock() + 0.55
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
            if after_unit_sig != before_unit_sig or after_vp != before_vp or after_exp != before_exp:
                moved = True
                break
            if self.clock() >= deadline:
                break

        if (not moved or after_obs.screen == ScreenKind.POPUP) and key in KEY_TO_DIR:
            # Blocked by ocean/edge OR rejected by a Zone-of-Control / warning popup!
            self.agent.blocked_dirs.add(KEY_TO_DIR[key])
            if not moved and len(self.agent.blocked_dirs) >= 8:
                # Completely boxed in (e.g. 1-tile island): skip turn cleanly
                self.agent.blocked_dirs.clear()
                self.send_key("space")
                self.sleep(0.10)
                after = self.capture()
                after_obs = observe_frame(after, captured_at=self.clock())
        elif (not moved or after_obs.screen == ScreenKind.POPUP) and key in ("b", "r", "i", "m", "f", "s"):
            # Illegal/no-op order OR Civ I warning popup (e.g. "Water needed for irrigation",
            # River road without Bridge Building): blacklist this order on this tile so we never loop!
            self.agent.blocked_orders.add(key)
            if not moved:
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
