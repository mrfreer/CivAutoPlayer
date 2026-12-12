"""Live Pure-Vision + Isolated RAM Oracle Pilot Runner (DOSBox turbo mode).

Runs ``civ_env.controller.VisionController`` (100% pure vision — zero RAM
inputs) against a dedicated DOSBox instance configured via ``civ_env.turbo``,
while independently reading DOSBox RAM *strictly inside civ_eval* to score
perception accuracy, native turns, wall-clock s/turn, and automated Victory/Defeat.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
from typing import Optional

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import gamestate
import winio
from civ_env.controller import ControllerStop, VisionController
from civ_env.turbo import build_dosbox_config
from civ_env.types import ScreenKind
from civ_eval.oracle import GameOutcome, detect_outcome, extract_oracle_state, score_perception


def _resolve_package() -> Path:
    latest = ROOT / "build" / "worker-package-latest.json"
    data = json.loads(latest.read_text(encoding="utf-8"))
    return Path(data["folder"])


def _safe_send_key(hwnd: int, key: str, mods: Optional[list[str]] = None) -> None:
    if not winio.BACKGROUND and not winio.ready(hwnd):
        winio.focus(hwnd)
        time.sleep(0.05)
    winio.key(key, mods=mods or ())


def _safe_send_click(hwnd: int, x: int, y: int) -> None:
    if not winio.BACKGROUND and not winio.ready(hwnd):
        winio.focus(hwnd)
        time.sleep(0.05)
    winio.click(hwnd, x, y)


def run_pilot(
    *,
    turns: int = 15,
    cycles: str = "max",
    max_seconds: int = 240,
    save_dir: Optional[Path] = None,
    difficulty: str = "chieftain",
    background: bool = True,
    package_dir: Optional[Path] = None,
    output_dir: Optional[Path] = None,
    status_file: Optional[Path] = None,
    stop_file: Optional[Path] = None,
) -> dict:
    package = package_dir or _resolve_package()
    output = output_dir or ROOT / "build"
    output.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_dir = output / f"vision-pilot-{stamp}"
    game_dir = run_dir / "game"
    shutil.copytree(package / "game", game_dir)

    if save_dir is not None:
        for ext in ("CIVIL0.SVE", "CIVIL0.MAP"):
            shutil.copyfile(save_dir / ext, game_dir / ext)

    conf_path = build_dosbox_config(
        package / "dosbox-base.conf",
        run_dir / "dosbox-turbo.conf",
        cycles=cycles,
        mute_audio=True,
    )
    dosbox = package / "dosbox" / "DOSBox.exe"
    cmd = [
        str(dosbox),
        "-conf", str(conf_path),
        "-c", f"mount c \"{game_dir}\"",
        "-c", "c:",
        "-c", "civ.exe",
    ]
    proc = subprocess.Popen(cmd, cwd=str(run_dir))

    # Keep Windows awake only while this benchmark pilot is actively running
    # (official Win32 SetThreadExecutionState; automatically cleared in finally).
    _es_set = False
    try:
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
        _es_set = True
    except Exception:
        pass

    report: dict = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "run_dir": str(run_dir),
        "cycles": cycles,
        "target_turns": turns,
        "save_dir": str(save_dir) if save_dir else None,
        "perception_samples": [],
        "outcome": GameOutcome.IN_PROGRESS.value,
        "stop_reason": None,
    }

    try:
        # Wait for DOSBox window
        hwnd = None
        deadline = time.monotonic() + 25.0
        while time.monotonic() < deadline and hwnd is None:
            hwnd = winio.find_dosbox(proc.pid)
            time.sleep(0.25)
        if hwnd is None:
            raise RuntimeError("DOSBox window did not appear")

        winio.TARGET_HWND = hwnd
        winio.BACKGROUND = background
        if not background:
            winio.focus(hwnd)

        # Boot Civ I using the harness launcher into Turn 1, then hand 100%
        # pure-vision control over to VisionController.
        import civbot
        if save_dir is not None:
            booted = civbot.start_saved_game(hwnd)
        else:
            booted = civbot.start_new_game(hwnd, difficulty, "Romans")
        if not booted:
            raise RuntimeError("Failed to boot Civilization to the map")

        # Isolated read-only RAM oracle (NEVER passed to VisionController!)
        oracle_gs = gamestate.GameState(hwnd)
        controller = VisionController(
            capture_fn=lambda: winio.capture(hwnd),
            send_key_fn=lambda k: _safe_send_key(hwnd, k),
            send_key_mods_fn=lambda k, mods: _safe_send_key(hwnd, k, mods=mods),
            send_click_fn=lambda x, y: _safe_send_click(hwnd, x, y),
            type_text_fn=lambda text: winio.type_text(text, interval=0.05),
        )

        start_native: Optional[int] = None
        last_scored_turn: Optional[int] = None
        last_heartbeat_turn: int = -1
        saved_spaceship_shot = False
        arrival_shots = 0
        fame_path = run_dir / "game" / "FAME.DTA"
        fame_init = fame_path.read_bytes() if fame_path.is_file() else b""
        had_cities = False
        me_civ: Optional[int] = None
        recent_actions: list[dict] = []
        decision_log: list[dict] = []
        loop_start = time.monotonic()
        active_seconds = 0.0
        last_step_ts = loop_start
        last_status_ts = 0.0

        while active_seconds < max_seconds:
            if stop_file is not None and stop_file.exists():
                report["stop_reason"] = "stop_requested"
                break
            now_ts = time.monotonic()
            active_seconds += min(max(0.0, now_ts - last_step_ts), 60.0)
            last_step_ts = now_ts
            # Capture isolated ground-truth snapshot BEFORE controller mutates the turn
            pre_snap = oracle_gs.snapshot()
            obs, res = controller.step()
            if status_file is not None and time.monotonic() - last_status_ts >= 3:
                progress = {"phase": "science-first", "turns": controller.belief.turns_observed,
                            "year": controller.belief.year}
                temporary = status_file.with_suffix(".tmp")
                temporary.write_text(json.dumps(progress), encoding="utf-8")
                temporary.replace(status_file)
                last_status_ts = time.monotonic()
            if obs.screen == ScreenKind.ADVISOR_F6 and controller.last_f6_img is not None:
                try:
                    controller.last_f6_img.save(run_dir / "f6_screen.png")
                except Exception:
                    pass
            if controller.last_spaceship_img is not None and (
                res.action == "open_world_spaceships"
                or (obs.screen == ScreenKind.SPACESHIP and res.action == "spaceship:close")
            ):
                try:
                    controller.last_spaceship_img.save(run_dir / "spaceship_screen.png")
                except Exception:
                    pass
            elif res.action.startswith("spaceship_subpart:") and not saved_spaceship_shot:
                try:
                    winio.capture(hwnd).save(run_dir / "spaceship_subpart.png")
                    saved_spaceship_shot = True
                except Exception:
                    pass
            elif res.action == "spaceship:close" and res.after_screen == ScreenKind.SPACESHIP:
                try:
                    winio.capture(hwnd).save(run_dir / "spaceship_unknown_close.png")
                except Exception:
                    pass
            if res.action in ("spaceship:launch", "spaceship:launch_confirmed"):
                try:
                    winio.capture(hwnd).save(run_dir / "spaceship_launched.png")
                except Exception:
                    pass
            if obs.screen == ScreenKind.VICTORY or res.after_screen == ScreenKind.VICTORY or controller.victory_detected:
                try:
                    winio.capture(hwnd).save(run_dir / "victory_screen.png")
                except Exception:
                    pass
            if (
                controller.agent.spaceship_launched
                and arrival_shots < 12
                and obs.screen != ScreenKind.MAP
                and controller.belief.year is not None
                and (
                    controller.agent.spaceship_arrival_year is None
                    or controller.belief.year >= controller.agent.spaceship_arrival_year - 2
                )
            ):
                try:
                    winio.capture(hwnd).save(run_dir / f"arrival_{arrival_shots:02d}.png")
                    arrival_shots += 1
                except Exception:
                    pass
            entry = {
                "step": controller.steps_taken,
                "screen": obs.screen.value,
                "action": res.action,
                "status": res.status.value,
                "after": res.after_screen.value,
                "reason": res.reason,
            }
            recent_actions.append(entry)
            if len(recent_actions) > 30:
                recent_actions.pop(0)
            if any(
                res.action.startswith(p)
                for p in (
                    "build:",
                    "research:",
                    "government:",
                    "rate:",
                    "revolution:",
                    "f1_queue_switch:",
                    "f1_queue_buy:",
                    "f1_synced:",
                    "open_city:",
                    "city_click_change",
                    "city_rush_buy:",
                    "f6_synced:",
                    "palace:",
                    "quiz:",
                    "spaceship:",
                    "spaceship_subpart:",
                    "open_world_spaceships",
                    "unit:Settlers:b",
                )
            ):
                decision_log.append({**entry, "turn_est": controller.belief.turns_observed})

            # Read-only external oracle check (strictly outside VisionController)
            snap = oracle_gs.snapshot()
            score_snap = pre_snap if (pre_snap is not None and res.action == "end_turn") else snap
            if snap is not None:
                if me_civ is None:
                    if controller.belief.active_unit is not None:
                        me_civ = snap.civ_id(controller.belief.active_unit.civ_adj) or 1
                    elif controller.belief.cities:
                        first_city = next(iter(controller.belief.cities)).lower()
                        for c_info in snap.cities():
                            if str(c_info.get("name", "")).lower() == first_city:
                                me_civ = c_info.get("owner")
                                break
                        if me_civ is None:
                            me_civ = snap.civ_id("Romans") or 1
                    elif obs.screen == ScreenKind.MAP and save_dir is not None:
                        me_civ = snap.civ_id("Romans") or 1
                if me_civ is not None:
                    oracle = extract_oracle_state(snap, me_civ)
                    if oracle.own_cities > 0:
                        had_cities = True
                    if oracle.native_turn is not None:
                        if start_native is None:
                            start_native = oracle.native_turn
                        elapsed_turns = oracle.native_turn - start_native
                        if obs.screen == ScreenKind.MAP and res.action != "end_turn" and oracle.native_turn != last_scored_turn:
                            ps = score_perception(controller.belief, extract_oracle_state(score_snap or snap, me_civ))
                            sample = {
                                "native_turn": oracle.native_turn,
                                "elapsed_turns": elapsed_turns,
                                "year": oracle.year,
                                "accuracy": round(ps.accuracy, 4),
                                "checks_passed": ps.checks_passed,
                                "checks_total": ps.checks_total,
                                "cities": oracle.own_cities,
                                "pop": oracle.own_population,
                                "gold": oracle.gold,
                                "government": oracle.government,
                                "techs_oracle": len(snap.techs(me_civ)),
                                "techs_vision": len(controller.belief.known_techs),
                                "explored_vision": controller.belief.explored_tiles,
                            }
                            if ps.accuracy < 1.0:
                                sample["mismatches"] = {
                                    "year": (controller.belief.year, oracle.year),
                                    "gold": (controller.belief.gold, oracle.gold),
                                    "rates": (
                                        (controller.belief.lux_rate, controller.belief.tax_rate, controller.belief.science_rate),
                                        (oracle.lux_rate, oracle.tax_rate, oracle.science_rate),
                                    ),
                                }
                            report["perception_samples"].append(sample)
                            last_scored_turn = oracle.native_turn
                            if elapsed_turns // 25 > last_heartbeat_turn:
                                last_heartbeat_turn = elapsed_turns // 25
                                own_c = snap.cities(me_civ)
                                bld_cnt = sum(bin(c.get("buildings", 0)).count("1") for c in own_c)
                                riot_cnt = sum(1 for c in own_c if c.get("disorder"))
                                print(
                                    f"[T{elapsed_turns:03d} {oracle.year:+d} | {time.monotonic()-loop_start:5.0f}s] "
                                    f"cities={oracle.own_cities} pop={oracle.own_population} units={oracle.own_units} "
                                    f"bld={bld_cnt} riot={riot_cnt} gov={oracle.government} "
                                    f"techs={len(snap.techs(me_civ))}/{len(controller.belief.known_techs)} gold={oracle.gold}",
                                    file=sys.stderr,
                                    flush=True,
                                )
                        outcome = detect_outcome(oracle, had_cities=had_cities, screen=obs.screen)
                        if outcome != GameOutcome.IN_PROGRESS:
                            report["outcome"] = outcome.value
                            report["stop_reason"] = outcome.value
                            break
                        if elapsed_turns >= turns:
                            report["stop_reason"] = "turn_limit"
                            break

            fame_updated = fame_path.is_file() and fame_path.read_bytes() != fame_init
            if controller.victory_detected or obs.screen == ScreenKind.VICTORY or res.after_screen == ScreenKind.VICTORY:
                report["outcome"] = GameOutcome.SPACESHIP_VICTORY.value
                report["stop_reason"] = GameOutcome.SPACESHIP_VICTORY.value
                break
            if (
                controller.agent.spaceship_launched
                and had_cities
                and fame_updated
            ):
                report["outcome"] = GameOutcome.SPACESHIP_VICTORY.value
                report["stop_reason"] = GameOutcome.SPACESHIP_VICTORY.value
                break
            if obs.screen == ScreenKind.DEFEAT:
                report["outcome"] = GameOutcome.DEFEAT.value
                report["stop_reason"] = obs.screen.value
                break

        wall_s = time.monotonic() - loop_start
        samples = report["perception_samples"]
        elapsed = samples[-1]["elapsed_turns"] if samples else 0
        mean_acc = (
            sum(s["accuracy"] for s in samples) / len(samples)
            if samples
            else None
        )
        final_snap = oracle_gs.snapshot()
        final_techs = sorted(final_snap.techs(me_civ)) if (final_snap is not None and me_civ is not None) else []
        final_cities = [
            {
                "name": c.get("name"),
                "size": c.get("size"),
                "production": c.get("production"),
                "shields": c.get("shields"),
                "disorder": c.get("disorder"),
                "buildings_count": bin(c.get("buildings", 0)).count("1"),
            }
            for c in (final_snap.cities(me_civ) if (final_snap is not None and me_civ is not None) else [])
        ]
        report.update({
            "finished_at": datetime.now(timezone.utc).isoformat(),
            "wall_seconds": round(wall_s, 2),
            "steps_taken": controller.steps_taken,
            "elapsed_native_turns": elapsed,
            "seconds_per_turn": round(wall_s / elapsed, 2) if elapsed > 0 else None,
            "mean_perception_accuracy": round(mean_acc, 4) if mean_acc is not None else None,
            "stop_reason": report["stop_reason"] or "wall_limit",
            "decisions_count": len(decision_log),
            "decision_log": decision_log[-80:],
            "recent_actions": recent_actions,
            "final_techs_oracle": final_techs,
            "final_cities_oracle": final_cities,
            "final_spaceship_vision": dict(controller.agent.spaceship_parts_built),
            "spaceship_launched": controller.agent.spaceship_launched,
            "spaceship_arrival_year": controller.agent.spaceship_arrival_year,
        })
        try:
            if hwnd is not None:
                winio.capture(hwnd).save(run_dir / "last_screen.png")
                report["last_screen"] = str(run_dir / "last_screen.png")
        except Exception:
            pass
    except ControllerStop as exc:
        wall_s = time.monotonic() - loop_start
        samples = report["perception_samples"]
        elapsed = samples[-1]["elapsed_turns"] if samples else 0
        mean_acc = (
            sum(s["accuracy"] for s in samples) / len(samples)
            if samples
            else None
        )
        fame_updated = fame_path.is_file() and fame_path.read_bytes() != fame_init
        if controller.agent.spaceship_launched and had_cities and fame_updated:
            report["outcome"] = GameOutcome.SPACESHIP_VICTORY.value
            stop_str = GameOutcome.SPACESHIP_VICTORY.value
        else:
            stop_str = str(exc)
        final_snap = oracle_gs.snapshot()
        final_techs = sorted(final_snap.techs(me_civ)) if (final_snap is not None and me_civ is not None) else []
        final_cities = [
            {
                "name": c.get("name"),
                "size": c.get("size"),
                "production": c.get("production"),
                "shields": c.get("shields"),
                "disorder": c.get("disorder"),
                "buildings_count": bin(c.get("buildings", 0)).count("1"),
            }
            for c in (final_snap.cities(me_civ) if (final_snap is not None and me_civ is not None) else [])
        ]
        report.update({
            "finished_at": datetime.now(timezone.utc).isoformat(),
            "wall_seconds": round(wall_s, 2),
            "steps_taken": controller.steps_taken,
            "elapsed_native_turns": elapsed,
            "seconds_per_turn": round(wall_s / elapsed, 2) if elapsed > 0 else None,
            "mean_perception_accuracy": round(mean_acc, 4) if mean_acc is not None else None,
            "stop_reason": stop_str,
            "decisions_count": len(decision_log),
            "decision_log": decision_log[-80:],
            "recent_actions": recent_actions,
            "final_techs_oracle": final_techs,
            "final_cities_oracle": final_cities,
            "final_spaceship_vision": dict(controller.agent.spaceship_parts_built),
            "spaceship_launched": controller.agent.spaceship_launched,
            "spaceship_arrival_year": controller.agent.spaceship_arrival_year,
        })
        try:
            if hwnd is not None:
                winio.capture(hwnd).save(run_dir / "last_screen.png")
                report["last_screen"] = str(run_dir / "last_screen.png")
        except Exception:
            pass
    finally:
        if _es_set:
            try:
                import ctypes
                ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)  # ES_CONTINUOUS
            except Exception:
                pass
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()

    out_path = output / "vision-pilot-latest.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--turns", type=int, default=15)
    ap.add_argument("--cycles", default="max")
    ap.add_argument("--max-seconds", type=int, default=240)
    ap.add_argument("--save-dir", type=Path, default=None)
    ap.add_argument("--difficulty", default="chieftain")
    ap.add_argument("--package-dir", type=Path)
    ap.add_argument("--output-dir", type=Path)
    ap.add_argument("--status-file", type=Path)
    ap.add_argument("--stop-file", type=Path)
    ap.add_argument("--foreground", action="store_true")
    ap.add_argument("--check", action="store_true", help="Check bundled imports and quiz assets without starting a game")
    args = ap.parse_args()
    if args.check:
        import quiz
        prereqs, pictures = quiz.library()
        if not prereqs or not pictures:
            raise RuntimeError("Missing quiz assets")
        print(json.dumps({"player": "science-first", "quiz_technologies": len(prereqs), "quiz_pictures": len(pictures)}))
        return
    res = run_pilot(
        turns=args.turns,
        cycles=args.cycles,
        max_seconds=args.max_seconds,
        save_dir=args.save_dir,
        difficulty=args.difficulty,
        background=not args.foreground,
        package_dir=args.package_dir,
        output_dir=args.output_dir,
        status_file=args.status_file,
        stop_file=args.stop_file,
    )
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
