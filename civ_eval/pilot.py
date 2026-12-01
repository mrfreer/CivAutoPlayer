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
    if not winio.BACKGROUND and not winio.is_focused(hwnd):
        winio.focus(hwnd)
        time.sleep(0.05)
    winio.key(key, mods=mods or ())


def _safe_send_click(hwnd: int, x: int, y: int) -> None:
    if not winio.BACKGROUND and not winio.is_focused(hwnd):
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
) -> dict:
    package = _resolve_package()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_dir = ROOT / "build" / f"vision-pilot-{stamp}"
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
        had_cities = False
        me_civ: Optional[int] = None
        recent_actions: list[dict] = []
        decision_log: list[dict] = []
        loop_start = time.monotonic()

        while time.monotonic() - loop_start < max_seconds:
            # Capture isolated ground-truth snapshot BEFORE controller mutates the turn
            pre_snap = oracle_gs.snapshot()
            obs, res = controller.step()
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
                    "f1_synced:",
                    "open_city:",
                    "city_click_change",
                    "f6_synced:",
                    "palace:",
                    "quiz:",
                    "spaceship:",
                    "unit:Settlers:b",
                )
            ):
                decision_log.append({**entry, "turn_est": controller.belief.turns_observed})

            # Read-only external oracle check (strictly outside VisionController)
            snap = oracle_gs.snapshot()
            score_snap = pre_snap if (pre_snap is not None and res.action == "end_turn") else snap
            if snap is not None:
                if me_civ is None and controller.belief.active_unit is not None:
                    me_civ = snap.civ_id(controller.belief.active_unit.civ_adj) or 1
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
                        outcome = detect_outcome(oracle, had_cities=had_cities, screen=obs.screen)
                        if outcome != GameOutcome.IN_PROGRESS:
                            report["outcome"] = outcome.value
                            report["stop_reason"] = outcome.value
                            break
                        if elapsed_turns >= turns:
                            report["stop_reason"] = "turn_limit"
                            break

            if obs.screen in (ScreenKind.DEFEAT, ScreenKind.VICTORY):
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
        report.update({
            "finished_at": datetime.now(timezone.utc).isoformat(),
            "wall_seconds": round(wall_s, 2),
            "steps_taken": controller.steps_taken,
            "elapsed_native_turns": elapsed,
            "seconds_per_turn": round(wall_s / elapsed, 2) if elapsed > 0 else None,
            "mean_perception_accuracy": round(mean_acc, 4) if mean_acc is not None else None,
            "stop_reason": report["stop_reason"] or "wall_limit",
            "decisions_count": len(decision_log),
            "decision_log": decision_log[-60:],
            "recent_actions": recent_actions,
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
        report.update({
            "finished_at": datetime.now(timezone.utc).isoformat(),
            "wall_seconds": round(wall_s, 2),
            "steps_taken": controller.steps_taken,
            "elapsed_native_turns": elapsed,
            "seconds_per_turn": round(wall_s / elapsed, 2) if elapsed > 0 else None,
            "mean_perception_accuracy": round(mean_acc, 4) if mean_acc is not None else None,
            "stop_reason": str(exc),
            "decisions_count": len(decision_log),
            "decision_log": decision_log[-60:],
            "recent_actions": recent_actions,
        })
        try:
            if hwnd is not None:
                winio.capture(hwnd).save(run_dir / "last_screen.png")
                report["last_screen"] = str(run_dir / "last_screen.png")
        except Exception:
            pass
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()

    out_path = ROOT / "build" / "vision-pilot-latest.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--turns", type=int, default=15)
    ap.add_argument("--cycles", default="max")
    ap.add_argument("--max-seconds", type=int, default=240)
    ap.add_argument("--save-dir", type=Path, default=None)
    ap.add_argument("--difficulty", default="chieftain")
    args = ap.parse_args()
    res = run_pilot(
        turns=args.turns,
        cycles=args.cycles,
        max_seconds=args.max_seconds,
        save_dir=args.save_dir,
        difficulty=args.difficulty,
    )
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
