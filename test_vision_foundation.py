"""Tests for Phase 1 pure-vision decoders, belief model, turbo config, and RAM oracle."""
from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image

import gamestate
from civ_env import (
    ScreenKind,
    build_dosbox_config,
    classify_screen,
    decode_city_screen,
    decode_minimap,
    decode_panel,
    observe_frame,
    pop_to_city_size,
    register_minimap,
)
from civ_env.minimap import LAND, OCEAN, WORLD_H, WORLD_W
from civ_eval import GameOutcome, OracleState, detect_outcome, extract_oracle_state, score_perception
from civ_strategy import terrain_yield
from civ_world import WorldBelief

ROOT = Path(__file__).resolve().parent
FIX = ROOT / "tests" / "fixtures"


class PureVisionDecoderTests(unittest.TestCase):
    def test_panel_decoder_reads_real_map_fixtures_without_mutating_glyphs(self):
        img = Image.open(FIX / "crowded_map.png")
        panel = decode_panel(img)
        self.assertIsNotNone(panel)
        self.assertEqual(panel.population_people, 760_000)
        self.assertEqual(panel.year, 180)
        self.assertEqual(panel.year_text, "180 AD")
        self.assertEqual(panel.gold, 167)
        self.assertEqual((panel.lux_rate, panel.tax_rate, panel.science_rate), (30, 10, 60))
        self.assertFalse(panel.end_of_turn)
        self.assertIsNotNone(panel.active_unit)
        self.assertEqual(panel.active_unit.unit_type, "Settlers")
        self.assertEqual(panel.active_unit.home_city, "Rome")
        self.assertEqual(panel.active_unit.terrain, "Grassland")
        self.assertEqual(panel.active_unit.improvements, ("Road", "Irrigation"))

    def test_panel_decoder_handles_veteran_and_end_of_turn(self):
        vet = decode_panel(Image.open(FIX / "failure_id_veteran_scout.png"))
        self.assertIsNotNone(vet)
        self.assertEqual(vet.year, 340)
        self.assertEqual(vet.gold, 33)
        self.assertTrue(vet.active_unit.veteran)
        self.assertEqual(vet.active_unit.unit_type, "Militia")
        self.assertEqual(vet.active_unit.terrain, "Forest")

        eot = decode_panel(Image.open(FIX / "failure_end_turn.png"))
        self.assertIsNotNone(eot)
        self.assertEqual(eot.year, 1794)
        self.assertEqual(eot.gold, 82)
        self.assertEqual((eot.lux_rate, eot.tax_rate, eot.science_rate), (0, 60, 40))
        self.assertIsNone(eot.active_unit)
        self.assertTrue(eot.end_of_turn)

    def test_city_screen_decoder_reads_name_size_and_buildings(self):
        self.assertEqual(pop_to_city_size(10_000), 1)
        self.assertEqual(pop_to_city_size(30_000), 2)
        self.assertEqual(pop_to_city_size(60_000), 3)
        self.assertEqual(pop_to_city_size(100_000), 4)

        rome = decode_city_screen(Image.open(FIX / "city_roster_rome.png"))
        self.assertIsNotNone(rome)
        self.assertEqual(rome.name, "Rome")
        self.assertEqual(rome.size, 1)
        self.assertIn("PALACE", rome.buildings)

        byz = decode_city_screen(Image.open(FIX / "city_roster_byzantium.png"))
        self.assertIsNotNone(byz)
        self.assertEqual(byz.size, 3)
        self.assertIn("LIGHTHOUSE", byz.buildings)
        self.assertIn("GRANARY", byz.buildings)

    def test_screen_classifier_distinguishes_major_screens(self):
        self.assertEqual(classify_screen(Image.open(FIX / "crowded_map.png")), ScreenKind.MAP)
        self.assertEqual(classify_screen(Image.open(FIX / "city_roster_rome.png")), ScreenKind.CITY)
        self.assertEqual(classify_screen(Image.open(FIX / "runtime_production.png")), ScreenKind.PRODUCTION_MENU)
        self.assertEqual(classify_screen(Image.open(FIX / "runtime_science.png")), ScreenKind.SCIENCE_MENU)
        self.assertEqual(classify_screen(Image.open(FIX / "government.png")), ScreenKind.GOVERNMENT_MENU)
        self.assertEqual(classify_screen(Image.open(FIX / "conversation.png")), ScreenKind.DIPLOMACY)
        self.assertEqual(classify_screen(Image.open(FIX / "readiness_unknown_city.png")), ScreenKind.POPUP)
        self.assertEqual(classify_screen(Image.open(FIX / "chieftain_green_note.png")), ScreenKind.POPUP)
        self.assertEqual(classify_screen(Image.open(FIX / "zoc_red_note.png")), ScreenKind.POPUP)
        self.assertEqual(classify_screen(Image.open(FIX / "small_grey_popup.png")), ScreenKind.POPUP)
        self.assertEqual(classify_screen(Image.open(FIX / "palace_improve.png")), ScreenKind.INFORMATIONAL)
        self.assertEqual(classify_screen(Image.open(FIX / "palace_select_style.png")), ScreenKind.INFORMATIONAL)
        self.assertEqual(classify_screen(Image.open(FIX / "newspaper_revolution.png")), ScreenKind.INFORMATIONAL)
        self.assertEqual(classify_screen(Image.open(FIX / "rival_spaceship_notice.png")), ScreenKind.INFORMATIONAL)
        self.assertEqual(classify_screen(Image.open(FIX / "autosave_3000bc.png")), ScreenKind.POPUP)
        self.assertEqual(classify_screen(Image.open(FIX / "f1_city_status.png")), ScreenKind.ADVISOR_F1)
        self.assertEqual(classify_screen(Image.open(FIX / "f6_science.png")), ScreenKind.ADVISOR_F6)
        self.assertEqual(classify_screen(Image.open(FIX / "dimmed_map.png")), ScreenKind.TRANSITION)

        # Short grey Production Menu opened over City Screen (red EXIT + blue bottom-left still visible!)
        from civ_env.panel import normalize_frame
        city_base = normalize_frame(Image.open(FIX / "city_roster_rome.png")).copy()
        prod_src = normalize_frame(Image.open(FIX / "runtime_production.png"))
        city_base.paste(prod_src.crop((82, 8, 270, 96)), (82, 8))
        self.assertEqual(classify_screen(city_base), ScreenKind.PRODUCTION_MENU)
        # Deep-space launch/arrival cutscene ("set forth on a journey") must never trip unknown_screen_stall
        self.assertEqual(classify_screen(Image.open(FIX / "space_cutscene.png")), ScreenKind.INFORMATIONAL)

    def test_f1_city_status_and_f6_science_decoders(self):
        from civ_env.advisors import decode_f1_city_status, decode_f6_science_report
        f1 = decode_f1_city_status(Image.open(FIX / "f1_city_status.png"))
        self.assertIsNotNone(f1)
        self.assertEqual(f1.government, "Despotism")
        self.assertEqual(len(f1.cities), 1)
        rome = f1.cities[0]
        self.assertEqual(rome.name, "Rome")
        self.assertEqual(rome.size, 1)
        self.assertEqual(rome.production, "Militia")
        self.assertEqual((rome.shields, rome.cost), (3, 10))

        f6 = decode_f6_science_report(Image.open(FIX / "f6_science.png"))
        self.assertIsNotNone(f6)
        self.assertEqual(f6.government, "Despotism")
        self.assertEqual(f6.known_techs, frozenset({"Currency", "Bronze Working", "Pottery"}))

    def test_minimap_decode_and_wrapped_registration(self):
        mini = decode_minimap(Image.open(FIX / "selection_no_city" / "map-1" / "frame-00.png"))
        self.assertIsNotNone(mini.viewport_box)
        self.assertGreater(mini.land_pixels, 50)
        self.assertGreater(mini.ocean_pixels, 30)

        # Build a synthetic 80x50 world containing this minimap shifted across the x=79->0 wrap seam
        world = np.zeros((WORLD_H, WORLD_W), dtype=np.uint8)
        true_ox, true_oy = 72, 1
        oh, ow = mini.grid.shape
        for my in range(oh):
            for mx in range(ow):
                val = int(mini.grid[my, mx])
                if val in (LAND, OCEAN):
                    world[true_oy + my, (true_ox + mx) % WORLD_W] = val

        match = register_minimap(world, mini)
        self.assertIsNotNone(match)
        ox, oy, agreement = match
        self.assertEqual((ox, oy), (true_ox, true_oy))
        self.assertGreaterEqual(agreement, 0.99)

    def test_pure_vision_belief_matches_ground_truth_ram_oracle_on_paired_fixtures(self):
        for case in ("map-1", "map-2"):
            folder = FIX / "selection_no_city" / case
            img = Image.open(folder / "frame-00.png")
            sel = json.loads((folder / "selection.json").read_text(encoding="utf-8"))
            snap = gamestate.Snapshot((folder / "snapshot.bin").read_bytes())

            belief = WorldBelief()
            obs = observe_frame(img, captured_at=100.0)
            self.assertEqual(obs.screen, ScreenKind.MAP)
            belief.update(obs)
            self.assertGreater(belief.explored_tiles, 100)
            self.assertIsNotNone(belief.camera_center)

            oracle = extract_oracle_state(snap, sel["civ"])
            score = score_perception(belief, oracle)
            self.assertEqual(
                score.accuracy,
                1.0,
                f"{case} perception mismatch: {score} (belief year={belief.year} gold={belief.gold} "
                f"rates={(belief.lux_rate, belief.tax_rate, belief.science_rate)} unit={belief.active_unit} "
                f"vs oracle={oracle})",
            )

    def test_automated_victory_and_defeat_detection(self):
        base = OracleState(
            civ=1, native_turn=250, year=1750, gold=500, tax_rate=20, science_rate=70, lux_rate=10,
            government="Republic", own_cities=8, own_population=60, own_units=20,
            rival_cities=0, rival_units=0,
        )
        self.assertEqual(detect_outcome(base, had_cities=True), GameOutcome.CONQUEST_VICTORY)
        self.assertEqual(
            detect_outcome(base, had_cities=True, screen=ScreenKind.VICTORY),
            GameOutcome.SPACESHIP_VICTORY,
        )
        lost = OracleState(
            civ=1, native_turn=120, year=200, gold=0, tax_rate=10, science_rate=90, lux_rate=0,
            government="Monarchy", own_cities=0, own_population=0, own_units=0,
            rival_cities=12, rival_units=30,
        )
        self.assertEqual(detect_outcome(lost, had_cities=True), GameOutcome.DEFEAT)

    def test_dosbox_turbo_config_generation(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "build") as tmp:
            base = Path(tmp) / "base.conf"
            base.write_text("[sdl]\noutput=surface\nautolock=true\n\n[cpu]\ncycles=fixed 10000\n", encoding="utf-8")
            out = build_dosbox_config(base, Path(tmp) / "turbo.conf", cycles="max", mute_audio=True)
            txt = out.read_text(encoding="utf-8")
            self.assertIn("output=surface", txt)
            self.assertIn("autolock=false", txt)
            self.assertIn("cycles=max", txt)
            self.assertIn("nosound=true", txt)

    def test_authentic_civ1_terrain_yields(self):
        # Despotism caps >2 values by -1; Republic adds +1 trade on >=1 trade tiles; Railroad +50%
        self.assertEqual(terrain_yield("Grassland", irrigated=True, government="Despotism"), (2, 0, 0))
        self.assertEqual(terrain_yield("Grassland", irrigated=True, government="Monarchy"), (3, 0, 0))
        self.assertEqual(terrain_yield("Grassland", irrigated=True, road=True, government="Republic"), (3, 0, 2))
        self.assertEqual(terrain_yield("Hills", mined=True, railroad=True, government="Monarchy"), (1, 4, 0))
        self.assertEqual(terrain_yield("River", irrigated=True, railroad=True, government="Democracy"), (4, 0, 2))

    def test_blocked_unit_minimap_blink_never_loops(self):
        """Regression: +-1px minimap blink noise must never fake a verified move or loop forever."""
        from civ_env.controller import VisionController
        from civ_env.types import ActionStatus

        base = Image.open(FIX / "crowded_map.png").convert("RGB")
        blinky = base.copy()
        # Toggle 1 explored pixel inside the minimap (x=1..78, y=8..55) to mimic a blinking active unit
        blinky.putpixel((20, 20), (235, 235, 235))
        frames = [base, blinky]
        idx = [0]
        now = [0.0]
        sent: list[str] = []

        def fake_capture():
            img = frames[idx[0] % 2]
            idx[0] += 1
            return img

        def fake_sleep(dt: float):
            now[0] += dt

        ctrl = VisionController(
            capture_fn=fake_capture,
            send_key_fn=sent.append,
            sleep_fn=fake_sleep,
            clock_fn=lambda: now[0],
        )
        ctrl.agent.cities_founded_est = 3
        ctrl.belief.turns_observed = 100

        _, res1 = ctrl.step()
        self.assertEqual(res1.status, ActionStatus.UNCHANGED)
        self.assertGreaterEqual(len(ctrl.agent.blocked_dirs), 1)

        _, res2 = ctrl.step()
        self.assertNotEqual(res1.action, res2.action)

        # Within <= 10 steps on a frozen map, same_unit_stuck_guard must escape with Space
        saw_guard = False
        for _ in range(10):
            _, r = ctrl.step()
            if r.reason == "same_unit_stuck_guard" or r.action.endswith(":space"):
                saw_guard = True
                break
        self.assertTrue(saw_guard, f"Expected same_unit_stuck_guard escape, sent={sent}")

    def test_live_spaceship_screen_classified_and_respects_zero_prob(self):
        """Verified live capture of Civ I's Roman SpaceShip screen classifies as SPACESHIP."""
        from civ_env.controller import VisionController

        with Image.open(FIX / "spaceship_screen.png") as sp_img:
            frame = sp_img.copy()
        self.assertEqual(classify_screen(frame), ScreenKind.SPACESHIP)

        # At 0% Prob. of Success, controller must close preview (never launch a 0% ship!)
        sent: list[str] = []
        clicked: list[tuple[int, int]] = []
        now = [0.0]

        def fake_sleep(dt: float):
            now[0] += dt

        ctrl = VisionController(
            capture_fn=lambda: frame,
            send_key_fn=sent.append,
            send_click_fn=lambda x, y: clicked.append((x, y)),
            sleep_fn=fake_sleep,
            clock_fn=lambda: now[0],
        )
        ctrl.spaceship_screens_seen = 20
        obs, res = ctrl.step()
        self.assertEqual(obs.screen, ScreenKind.SPACESHIP)
        self.assertEqual(res.action, "spaceship:close")
        self.assertEqual(clicked, [])
        self.assertFalse(ctrl.agent.spaceship_launched)

    def test_quiz_unique_page_option_candidate_solves_explosives(self):
        """Regression: unique manual page+option intersection solves Explosives without AttributeError."""
        from civ_env.controller import VisionController

        with Image.open(FIX / "quiz_explosives.png") as q_img:
            frame = q_img.copy()
        self.assertEqual(classify_screen(frame), ScreenKind.QUIZ)

        # Simulate moving highlight down 2 rows to 'Gunpowder and Chemistry' (y=110) and pressing Enter.
        import numpy as np

        arr0 = np.asarray(frame.convert("RGB"))
        cyan_mask = (arr0[:, :, 0] == 12) & (arr0[:, :, 1] == 227) & (arr0[:, :, 2] == 235)
        bg_color = np.array([235, 235, 235], dtype=np.uint8)
        plain = arr0.copy()
        plain[cyan_mask] = bg_color

        def _frame_with_hl(y_top: int) -> Image.Image:
            a = plain.copy()
            band = a[y_top : y_top + 8, 102:280]
            bg_m = (band[:, :, 0] == 235) & (band[:, :, 1] == 235) & (band[:, :, 2] == 235)
            band[bg_m] = [12, 227, 235]
            return Image.fromarray(a)

        row_ys = [94, 102, 110, 118, 126, 134, 142, 150]
        state = {"row": 0, "done": False}
        sent: list[str] = []
        now = [0.0]

        def fake_capture():
            if state["done"]:
                return Image.new("RGB", (320, 200), (0, 0, 0))
            return _frame_with_hl(row_ys[state["row"]])

        def fake_send_key(k: str):
            sent.append(k)
            if k == "down":
                state["row"] = min(len(row_ys) - 1, state["row"] + 1)
            elif k == "up":
                state["row"] = max(0, state["row"] - 1)
            elif k == "enter":
                state["done"] = True

        ctrl = VisionController(
            capture_fn=fake_capture,
            send_key_fn=fake_send_key,
            sleep_fn=lambda dt: now.__setitem__(0, now[0] + dt),
            clock_fn=lambda: now[0],
        )
        obs, res = ctrl.step()
        self.assertEqual(obs.screen, ScreenKind.QUIZ)
        self.assertIn("Gunpowder and Chemistry", res.action)
        self.assertEqual(res.reason, "unique_page_option_candidate:Explosives")
        self.assertEqual(sent, ["down", "down", "enter"])

    def test_live_spaceship_type_dialog_picks_balanced_subparts(self):
        """Regression: Type? subpart dialog over Spaceship screen uses SPACESHIP_NAVY ink and balances subparts."""
        from civ_env.controller import VisionController

        with Image.open(FIX / "spaceship_type_dialog.png") as dlg_img:
            frame = dlg_img.copy()
        with Image.open(FIX / "spaceship_screen.png") as plain_img:
            plain = plain_img.copy()

        self.assertEqual(classify_screen(frame), ScreenKind.SPACESHIP)

        # Case 1: 00,000 pop -> clicks Habitation (y=93, x=117 -> click around x=129, y=96)
        clicked: list[tuple[int, int]] = []
        now = [0.0]
        state = {"clicked": False}

        def cap1():
            return plain if state["clicked"] else frame

        def clk1(x: int, y: int):
            clicked.append((x, y))
            state["clicked"] = True

        ctrl = VisionController(
            capture_fn=cap1,
            send_key_fn=lambda k: None,
            send_click_fn=clk1,
            sleep_fn=lambda dt: now.__setitem__(0, now[0] + dt),
            clock_fn=lambda: now[0],
        )
        obs, res = ctrl.step()
        self.assertEqual(obs.screen, ScreenKind.SPACESHIP)
        self.assertEqual(res.action, "spaceship_subpart:Habitation")
        self.assertEqual(len(clicked), 1)
        self.assertAlmostEqual(clicked[0][1], 96, delta=2)

        # Case 2: Non-zero population (simulate 10,000 by clearing '00,000' -> fallback to Habitation=1, Support=0%)
        # must pick Life Support (y=101 -> click around y=104)!
        import numpy as np

        arr2 = np.asarray(frame.convert("RGB")).copy()
        arr2[24:31, 240:285] = [255, 255, 255]  # blank pop so pop_val is None -> relies on Habitation=1 & Support=0%
        frame2 = Image.fromarray(arr2)
        clicked2: list[tuple[int, int]] = []
        state2 = {"clicked": False}

        ctrl2 = VisionController(
            capture_fn=lambda: plain if state2["clicked"] else frame2,
            send_key_fn=lambda k: None,
            send_click_fn=lambda x, y: (clicked2.append((x, y)), state2.__setitem__("clicked", True)),
            sleep_fn=lambda dt: now.__setitem__(0, now[0] + dt),
            clock_fn=lambda: now[0],
        )
        ctrl2._ss_subparts_picked["Habitation"] = 1
        _, res2 = ctrl2.step()
        self.assertEqual(res2.action, "spaceship_subpart:Life Support")
        self.assertEqual(len(clicked2), 1)
        self.assertAlmostEqual(clicked2[0][1], 104, delta=2)

        # Case 3: Habitation=1, Life Support=1, Support=100% (blank red Support row), Energy=0% -> Solar Panel (y=109)!
        arr3 = arr2.copy()
        arr3[31:39, 240:318] = [255, 255, 255]  # blank red 'Support: 0%'
        frame3 = Image.fromarray(arr3)
        clicked3: list[tuple[int, int]] = []
        state3 = {"clicked": False}

        ctrl3 = VisionController(
            capture_fn=lambda: plain if state3["clicked"] else frame3,
            send_key_fn=lambda k: None,
            send_click_fn=lambda x, y: (clicked3.append((x, y)), state3.__setitem__("clicked", True)),
            sleep_fn=lambda dt: now.__setitem__(0, now[0] + dt),
            clock_fn=lambda: now[0],
        )
        ctrl3._ss_subparts_picked["Habitation"] = 1
        ctrl3._ss_subparts_picked["Life Support"] = 1
        _, res3 = ctrl3.step()
        self.assertEqual(res3.action, "spaceship_subpart:Solar Panel")
        self.assertEqual(len(clicked3), 1)
        self.assertAlmostEqual(clicked3[0][1], 112, delta=2)

    def test_live_spaceship_launch_button_clicked_at_exact_box(self):
        """Verified live capture with LAUNCH button (x=242..317, y=188..197) clicks centroid ~(277, 192)."""
        import numpy as np
        from civ_env.controller import VisionController

        with Image.open(FIX / "spaceship_with_launch_btn.png") as sp_img:
            frame = sp_img.copy()
        self.assertEqual(classify_screen(frame), ScreenKind.SPACESHIP)

        # Blank '--- 0% ---' so fallback launch trigger (spaceship_screens_seen >= 15) tests the LAUNCH click
        arr = np.asarray(frame.convert("RGB")).copy()
        arr[110:120, 240:318] = [255, 255, 255]
        ready_frame = Image.fromarray(arr)

        clicked: list[tuple[int, int]] = []
        state = {"done": False}
        now = [0.0]

        ctrl = VisionController(
            capture_fn=lambda: Image.new("RGB", (320, 200), (0, 0, 0)) if state["done"] else ready_frame,
            send_key_fn=lambda k: None,
            send_click_fn=lambda x, y: (clicked.append((x, y)), state.__setitem__("done", True)),
            sleep_fn=lambda dt: now.__setitem__(0, now[0] + dt),
            clock_fn=lambda: now[0],
        )
        ctrl.spaceship_screens_seen = 15
        obs, res = ctrl.step()
        self.assertEqual(obs.screen, ScreenKind.SPACESHIP)
        self.assertEqual(res.action, "spaceship:launch")
        self.assertEqual(len(clicked), 1)
        cx, cy = clicked[0]
        self.assertTrue(242 <= cx <= 317 and 188 <= cy <= 197, f"Click {(cx, cy)} outside LAUNCH box")

    def test_delayed_spaceship_type_dialog_caught_after_settle(self):
        """Regression: delayed Type? dialog appearing 0.4s after Spaceship screen is caught instead of Space-skipped."""
        from civ_env.controller import VisionController

        with Image.open(FIX / "spaceship_with_launch_btn.png") as sp_img:
            early = sp_img.copy()
        with Image.open(FIX / "spaceship_type_dialog.png") as dlg_img:
            settled = dlg_img.copy()

        calls = {"n": 0, "clicked": False}
        clicked: list[tuple[int, int]] = []
        now = [0.0]

        def cap():
            calls["n"] += 1
            if calls["clicked"]:
                return early
            # First capture shows spaceship while Civ I is still drawing Structurals;
            # second capture (after 0.45s settle-wait) shows the popped Type? dialog!
            return early if calls["n"] == 1 else settled

        ctrl = VisionController(
            capture_fn=cap,
            send_key_fn=lambda k: None,
            send_click_fn=lambda x, y: (clicked.append((x, y)), calls.__setitem__("clicked", True)),
            sleep_fn=lambda dt: now.__setitem__(0, now[0] + dt),
            clock_fn=lambda: now[0],
        )
        ctrl._ss_subparts_picked["Habitation"] = 1
        obs, res = ctrl.step()
        self.assertEqual(obs.screen, ScreenKind.SPACESHIP)
        self.assertEqual(res.action, "spaceship_subpart:Life Support")
        self.assertEqual(len(clicked), 1)

    def test_live_spaceship_energy_zero_bumps_structural_target(self):
        """Regression: 12-Structural ship with Energy: 0% & Prob: 0% auto-bumps structural_target."""
        from civ_env.controller import VisionController

        with Image.open(FIX / "spaceship_energy_zero_12str.png") as sp_img:
            frame = sp_img.copy()
        self.assertEqual(classify_screen(frame), ScreenKind.SPACESHIP)

        now = [0.0]
        ctrl = VisionController(
            capture_fn=lambda: frame,
            send_key_fn=lambda k: None,
            send_click_fn=lambda x, y: None,
            sleep_fn=lambda dt: now.__setitem__(0, now[0] + dt),
            clock_fn=lambda: now[0],
        )
        for k in ("Habitation", "Life Support", "Solar Panel", "Propulsion", "Fuel"):
            ctrl._ss_subparts_picked[k] = 2
        ctrl.agent.spaceship_parts_built = {"SS Structural": 12, "SS Component": 4, "SS Module": 6}
        obs, res = ctrl.step()
        self.assertEqual(obs.screen, ScreenKind.SPACESHIP)
        self.assertEqual(res.action, "spaceship:close")
        self.assertGreaterEqual(ctrl.agent.structural_target, 16)

    def test_f6_science_report_52_techs_7px_pitch_exact(self):
        """Regression: 52-tech late-game F6 at 7px row pitch decodes all 52 techs with zero misses."""
        from civ_env.advisors import decode_f6_science_report

        with Image.open(FIX / "f6_52techs.png") as f6_img:
            report = decode_f6_science_report(f6_img)
        self.assertIsNotNone(report)
        self.assertEqual(report.government, "Republic")
        self.assertEqual(len(report.known_techs), 52)
        for must_have in (
            "Alphabet",
            "Democracy",
            "Map Making",
            "Medicine",
            "Religion",
            "Railroad",
            "Physics",
            "Invention",
            "Chemistry",
            "Advanced Flight",
            "Banking",
            "Trade",
            "Space Flight",
            "Metallurgy",
            "Electricity",
            "Genetic Eng",
        ):
            self.assertIn(must_have, report.known_techs)

    def test_spaceship_launch_banner_and_alpha_centauri_arrival_victory(self):
        """Regression: live launch banner parses arrival year (1959) and Hall of Fame / cutscene triggers VICTORY."""
        from civ_env.controller import VisionController
        from civ_env.screen import is_hall_of_fame_screen, is_space_cutscene_frame

        with Image.open(FIX / "spaceship_launched_live.png") as launch_img:
            launch_frame = launch_img.copy()
        with Image.open(FIX / "overnight_hall_of_fame.png") as hof_img:
            hof_frame = hof_img.copy()
        with Image.open(FIX / "space_cutscene.png") as cut_img:
            cut_frame = cut_img.copy()

        self.assertEqual(classify_screen(launch_frame), ScreenKind.INFORMATIONAL)
        self.assertTrue(is_hall_of_fame_screen(hof_frame))
        self.assertTrue(is_space_cutscene_frame(cut_frame))

        now = [0.0]
        ctrl = VisionController(
            capture_fn=lambda: launch_frame,
            send_key_fn=lambda k: None,
            sleep_fn=lambda dt: now.__setitem__(0, now[0] + dt),
            clock_fn=lambda: now[0],
        )
        ctrl.agent.spaceship_launched = True
        ctrl.belief.year = 1934
        ctrl.step()
        self.assertEqual(ctrl.agent.spaceship_arrival_year, 1959)
        self.assertFalse(ctrl.victory_detected)

        # At arrival year (1959), deep-space landing cutscene triggers VICTORY immediately
        ctrl.belief.year = 1959
        ctrl.capture = lambda: cut_frame
        _, res_cut = ctrl.step()
        self.assertEqual(res_cut.after_screen, ScreenKind.VICTORY)
        self.assertTrue(ctrl.victory_detected)

        # Hall of Fame after launch also triggers VICTORY cleanly
        ctrl2 = VisionController(
            capture_fn=lambda: hof_frame,
            send_key_fn=lambda k: None,
            sleep_fn=lambda dt: now.__setitem__(0, now[0] + dt),
            clock_fn=lambda: now[0],
        )
        ctrl2.agent.spaceship_launched = True
        _, res_hof = ctrl2.step()
        self.assertEqual(res_hof.after_screen, ScreenKind.VICTORY)
        self.assertTrue(ctrl2.victory_detected)

    def test_spaceship_zero_population_reopens_habitation_module(self):
        """Regression: Population 00,000 with Support 100% & Prob 100% (no LAUNCH btn) reopens SS Module."""
        from civ_env.controller import VisionController

        with Image.open(FIX / "spaceship_zero_pop_100prob.png") as sp_img:
            frame = sp_img.copy()
        self.assertEqual(classify_screen(frame), ScreenKind.SPACESHIP)

        now = [0.0]
        ctrl = VisionController(
            capture_fn=lambda: frame,
            send_key_fn=lambda k: None,
            send_click_fn=lambda x, y: None,
            sleep_fn=lambda dt: now.__setitem__(0, now[0] + dt),
            clock_fn=lambda: now[0],
        )
        ctrl._ss_subparts_picked["Habitation"] = 1
        ctrl.agent.spaceship_parts_built = {"SS Structural": 28, "SS Component": 9, "SS Module": 3}
        _, res = ctrl.step()
        self.assertEqual(res.action, "spaceship:close")
        self.assertEqual(ctrl._ss_subparts_picked["Habitation"], 0)
        self.assertEqual(ctrl.agent.spaceship_parts_built["SS Module"], 2)

    def test_unconnected_first_component_mass_zero_never_wipes_counters(self):
        """Regression: unconnected first Propulsion/Module shows Mass: 0 tons and must NOT reset counters."""
        from civ_env.controller import VisionController

        with Image.open(FIX / "spaceship_screen.png") as sp_img:
            frame = sp_img.copy()
        now = [0.0]
        ctrl = VisionController(
            capture_fn=lambda: frame,
            send_key_fn=lambda k: None,
            send_click_fn=lambda x, y: None,
            sleep_fn=lambda dt: now.__setitem__(0, now[0] + dt),
            clock_fn=lambda: now[0],
        )
        ctrl._ss_subparts_picked["Propulsion"] = 1
        ctrl.agent.spaceship_parts_built["SS Component"] = 1
        ctrl.step()
        self.assertEqual(ctrl._ss_subparts_picked["Propulsion"], 1)
        self.assertEqual(ctrl.agent.spaceship_parts_built["SS Component"], 1)


if __name__ == "__main__":
    unittest.main()
