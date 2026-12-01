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
        self.assertEqual(classify_screen(Image.open(FIX / "palace_improve.png")), ScreenKind.INFORMATIONAL)
        self.assertEqual(classify_screen(Image.open(FIX / "palace_select_style.png")), ScreenKind.INFORMATIONAL)
        self.assertEqual(classify_screen(Image.open(FIX / "newspaper_revolution.png")), ScreenKind.INFORMATIONAL)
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


if __name__ == "__main__":
    unittest.main()
