"""Tests for pure-vision tile scanning, Science/Spaceship planner, and VisionController."""
from __future__ import annotations

from pathlib import Path
import unittest

from PIL import Image

from civ_env import (
    ActionStatus,
    ControllerStop,
    ScreenKind,
    TileSummary,
    VisionController,
    locate_blinking_unit,
    scan_viewport_tiles,
)
from civ_strategy import (
    EmpirePosture,
    ScienceAgentState,
    choose_government,
    choose_production,
    choose_rate_adjustment,
    choose_research,
    choose_unit_action,
    determine_posture,
)

ROOT = Path(__file__).resolve().parent
FIX = ROOT / "tests" / "fixtures"


class TileScannerTests(unittest.TestCase):
    def test_scan_viewport_detects_explored_land_ocean_and_cities(self):
        tiles = scan_viewport_tiles(Image.open(FIX / "selection_no_city" / "map-2" / "frame-00.png"))
        self.assertEqual(len(tiles), 15 * 12)
        explored = [t for t in tiles if t.explored]
        ocean = [t for t in explored if t.is_ocean]
        cities = [t for t in explored if t.is_city]
        self.assertGreater(len(explored), 40)
        self.assertGreater(len(ocean), 8)
        # New York and Washington are both visible on map-2/frame-00.png
        self.assertGreaterEqual(len(cities), 2)

    def test_locate_blinking_unit_from_two_frames(self):
        d = FIX / "selection_no_city" / "map-1"
        f0 = Image.open(d / "frame-00.png")
        found = None
        for idx in range(1, 8):
            pos = locate_blinking_unit(f0, Image.open(d / f"frame-0{idx}.png"))
            if pos is not None:
                found = pos
                break
        self.assertEqual(found, (7, 6))


class SciencePlannerTests(unittest.TestCase):
    def test_posture_transitions_through_space_race(self):
        self.assertEqual(determine_posture(num_cities=0), EmpirePosture.FOUND_CAPITAL)
        self.assertEqual(determine_posture(num_cities=2), EmpirePosture.EARLY_EXPANSION)
        self.assertEqual(determine_posture(num_cities=5), EmpirePosture.REPUBLIC_SCIENCE)
        self.assertEqual(
            determine_posture(num_cities=5, known_techs={"Space Flight"}),
            EmpirePosture.SPACE_RACE,
        )

    def test_research_follows_science_path_and_prereqs(self):
        pick, _ = choose_research(["Horseback Riding", "Monarchy", "Iron Working"])
        self.assertEqual(pick, "Monarchy")

        prereqs = {"Railroad": ["Steam Engine", "Bridge Building"], "Steam Engine": ["Invention"]}
        pick, reason = choose_research(["Horseback Riding", "Invention"], prereqs)
        self.assertEqual(pick, "Invention")
        self.assertIn("Steam Engine", reason)

        # Advances cleanly past Gunpowder all the way to Space Flight & Fusion Power
        pick, _ = choose_research(["Gunpowder", "Space Flight", "Chivalry"])
        self.assertEqual(pick, "Space Flight")

    def test_government_prefers_democracy_and_republic_over_monarchy(self):
        self.assertEqual(choose_government(["Despotism", "Monarchy", "Republic"])[0], "Republic")
        self.assertEqual(choose_government(["Monarchy", "Republic", "Democracy"])[0], "Democracy")

    def test_rate_adjustment_fixes_tax_ratchet_bug(self):
        # Low treasury raises tax
        adj, _ = choose_rate_adjustment(gold=5, tax_rate=10, lux_rate=0, science_rate=90, num_cities=2)
        self.assertEqual(adj, ("tax", 20))
        # Healthy treasury LOWERS tax back toward 10% to maximize science!
        adj, _ = choose_rate_adjustment(gold=200, tax_rate=40, lux_rate=0, science_rate=60, num_cities=3)
        self.assertEqual(adj, ("tax", 30))
        # Disorder raises luxury
        adj, _ = choose_rate_adjustment(gold=100, tax_rate=10, lux_rate=0, science_rate=90, has_disorder=True)
        self.assertEqual(adj, ("lux", 10))

    def test_production_closes_spaceship_and_allows_barracks(self):
        st = ScienceAgentState()
        st.defenders_built_by_city["Athens"] = 2

        # Space Race: Apollo -> 3 Modules -> 2 Components -> 15 Structurals
        pick, _ = choose_production(
            "Athens", ["Library", "Apollo Program", "SS Structural"],
            city_size=8, num_cities=6, known_techs={"Space Flight"}, state=st,
        )
        self.assertEqual(pick, "Apollo Program")

        pick, _ = choose_production(
            "Athens", ["SS Structural", "SS Component", "SS Module"],
            city_size=8, num_cities=6, known_techs={"Space Flight"}, state=st,
        )
        self.assertEqual(pick, "SS Module")

        st.spaceship_parts_built["SS Module"] = 3
        pick, _ = choose_production(
            "Athens", ["SS Structural", "SS Component", "SS Module"],
            city_size=8, num_cities=6, known_techs={"Space Flight"}, state=st,
        )
        self.assertEqual(pick, "SS Component")

        # Barracks is un-banned and eligible!
        pick, _ = choose_production(
            "Athens", ["Barracks", "Palace"],
            city_size=4, num_cities=4, state=st,
        )
        self.assertEqual(pick, "Barracks")

    def test_unit_actions_found_capital_improve_land_and_pursue_huts(self):
        # Capital founding on Grassland
        key, reason = choose_unit_action(
            unit_type="Settlers", terrain="Grassland", num_cities=0,
        )
        self.assertEqual(key, "b")
        self.assertEqual(reason, "found_capital")

        # Road then Railroad upgrade near a city
        tiles = (
            TileSummary(col=7, row=6, explored=True, is_ocean=False, is_city=False),
            TileSummary(col=6, row=6, explored=True, is_ocean=False, is_city=True),
        )
        key, _ = choose_unit_action(
            unit_type="Settlers", terrain="Grassland", improvements=(), num_cities=2,
            visible_tiles=tiles, unit_col=7, unit_row=6,
        )
        self.assertEqual(key, "r")
        key, reason = choose_unit_action(
            unit_type="Settlers", terrain="Grassland", improvements=("Road",), num_cities=2,
            visible_tiles=tiles, unit_col=7, unit_row=6, known_techs={"Railroad"},
        )
        self.assertEqual((key, reason), ("r", "upgrade_railroad"))

        # Scout chases visible tribal hut to the east
        hut_tiles = (
            TileSummary(col=7, row=6, explored=True, is_ocean=False),
            TileSummary(col=8, row=6, explored=True, is_ocean=False),
            TileSummary(col=9, row=6, explored=True, is_ocean=False, has_hut=True),
        )
        key, reason = choose_unit_action(
            unit_type="Militia", terrain="Plains", num_cities=1,
            visible_tiles=hut_tiles, unit_col=7, unit_row=6,
        )
        self.assertEqual(key, "kp6")
        self.assertIn("pursue_hut", reason)


class VisionControllerTests(unittest.TestCase):
    def test_controller_handles_end_turn_city_exit_and_unknown_city_popup(self):
        end_turn_img = Image.open(FIX / "failure_end_turn.png")
        map_img = Image.open(FIX / "crowded_map.png")
        city_img = Image.open(FIX / "city_roster_rome.png")
        popup_img = Image.open(FIX / "readiness_unknown_city.png")

        # 1. End of turn presses enter and verifies transition
        sent: list[str] = []
        frames = [end_turn_img, map_img]
        idx = [0]

        def cap():
            return frames[min(idx[0], len(frames) - 1)]

        def send(k):
            sent.append(k)
            idx[0] += 1

        ctrl = VisionController(cap, send, sleep_fn=lambda _: None, prereq_map={})
        obs, res = ctrl.step()
        self.assertEqual(obs.screen, ScreenKind.MAP)
        self.assertEqual(sent, ["enter"])
        self.assertEqual(res.status, ActionStatus.VERIFIED)

        # 2. City screen records Rome into WorldBelief and exits with esc
        sent.clear()
        frames = [city_img, map_img]
        idx[0] = 0
        obs, res = ctrl.step()
        self.assertEqual(obs.screen, ScreenKind.CITY)
        self.assertIn("Rome", ctrl.belief.cities)
        self.assertEqual(ctrl.belief.cities["Rome"].size, 1)
        self.assertEqual(sent, ["esc"])

        # 3. Unknown city popup cancels with esc
        sent.clear()
        frames = [popup_img, map_img]
        idx[0] = 0
        obs, res = ctrl.step()
        self.assertEqual(obs.screen, ScreenKind.POPUP)
        self.assertEqual(sent, ["esc"])

    def test_controller_fails_closed_on_consecutive_capture_errors(self):
        def broken_capture():
            raise RuntimeError("Empty DOSBox client")

        ctrl = VisionController(
            broken_capture,
            lambda _: None,
            sleep_fn=lambda _: None,
            prereq_map={},
            max_consecutive_errors=3,
        )
        ctrl.step()
        ctrl.step()
        with self.assertRaises(ControllerStop) as ctx:
            ctrl.step()
        self.assertIn("Empty DOSBox client", str(ctx.exception))

    def test_desired_government_upgrade_progresses_despotism_to_monarchy_republic_democracy(self):
        ctrl = VisionController(lambda: Image.open(FIX / "crowded_map.png"), lambda _: None, prereq_map={})
        self.assertIsNone(ctrl._desired_government_upgrade())
        ctrl.belief.known_techs.add("Monarchy")
        self.assertEqual(ctrl._desired_government_upgrade(), "Monarchy")
        ctrl.belief.government = "Monarchy"
        self.assertIsNone(ctrl._desired_government_upgrade())
        ctrl.belief.known_techs.add("The Republic")
        self.assertEqual(ctrl._desired_government_upgrade(), "Republic")
        ctrl.belief.government = "Republic"
        ctrl.belief.known_techs.add("Democracy")
        self.assertEqual(ctrl._desired_government_upgrade(), "Democracy")

    def test_observe_frame_unpacks_real_science_and_government_menus(self):
        from civ_env import observe_frame
        sci = observe_frame(Image.open(FIX / "runtime_science.png"), captured_at=1.0)
        self.assertEqual(sci.screen, ScreenKind.SCIENCE_MENU)
        self.assertGreaterEqual(len(sci.menu_items), 2)
        gov = observe_frame(Image.open(FIX / "government.png"), captured_at=2.0)
        self.assertEqual(gov.screen, ScreenKind.GOVERNMENT_MENU)
        self.assertGreaterEqual(len(gov.menu_items), 2)


if __name__ == "__main__":
    unittest.main()
