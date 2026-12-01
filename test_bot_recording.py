import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import diplomacy
import winio
from civbot import Bot, BotStop, main
from test_experiments import RecorderFixture, observation


class BotRecordingTests(RecorderFixture):
    def test_model_cannot_choose_settlers_at_size_one_or_full_support(self):
        for size, supported, expected in ((1, 1, 'size_one_settlers'),
                                           (2, 3, 'support_limit')):
            bot = Bot.__new__(Bot)
            bot.brain = SimpleNamespace(ask=Mock(return_value=('Settlers', 'expand', 'model')),
                                        last_result={'raw_choice':'Settlers'})
            bot.strategist = SimpleNamespace(text=lambda: 'expand')
            info = dict(size=size, defenders=1, supported=supported, cap=3, capital=True)
            with patch('civbot.brain.describe_empire', return_value='state'):
                choice = bot.brain_production(None, 1, 'Rome', {},
                                             ['Settlers','Militia','Temple'], info, 'Temple')
            self.assertEqual(choice, 'Temple')
            self.assertEqual(bot.production_trace['override'], expected)
            self.assertEqual(bot.production_trace['raw_model_choice'], 'Settlers')

    def test_focus_loss_is_a_normal_pause_not_a_control_error(self):
        bot = Bot.__new__(Bot)
        bot.hwnd = 1
        bot.recorder = SimpleNamespace(lost_all_cities=False, event=Mock())
        bot.max_turns = None
        bot.sync_game_clock=Mock()
        bot.turns_seen = {"3100 BC"}
        bot.wait_for_focus = Mock()
        bot.save_stop_evidence = Mock()
        bot.should_stop = Mock(side_effect=[False, False, True])
        bot.step = Mock(side_effect=winio.NotFocused("focus changed"))
        with (patch("civbot.user32.IsWindow", return_value=True),
              patch("civbot.winio.game_running", return_value=True),
              patch("civbot.winio.focus")):
            self.assertEqual(bot.run(), "user_stop")
        bot.recorder.event.assert_called_once_with("focus_pause", turn=1)

    def forced_bot(self, kind):
        bot = Bot.__new__(Bot)
        bot.recorder = None
        bot.state = None
        bot.snap = Mock(return_value=None)
        bot.force_temple = {"Rome"} if kind == "temple" else set()
        bot.force_defender = {"Rome"} if kind == "defender" else set()
        bot.planner = SimpleNamespace(chosen={}, decisions={}, choose=Mock())
        bot.managed = {}
        bot.turns_seen = {"3100 BC"}
        bot.last_year = "3100 BC"
        bot.production_guard = diplomacy.ProgressGuard()
        bot.grab = Mock(return_value=SimpleNamespace(is_city_screen=lambda: False))
        bot.brain = Mock()
        return bot

    def test_safety_order_survives_failed_input_and_clears_after_confirmation(self):
        menu = ("Rome", [("Settlers", 21, 100), ("Phalanx", 29, 100), ("Temple", 37, 100)])
        for kind, chosen in (("temple", "Temple"), ("defender", "Phalanx")):
            with self.subTest(kind=kind):
                bot = self.forced_bot(kind)
                pending = bot.force_temple if kind == "temple" else bot.force_defender
                bot.select_item = Mock(side_effect=[False, True])
                with (patch("civbot.production.read_menu", side_effect=[menu, menu, None]),
                      patch("civbot.time.sleep")):
                    bot.choose_production(object())
                    self.assertIn("Rome", pending)
                    bot.choose_production(object())
                    self.assertNotIn("Rome", pending)
                self.assertEqual([c.args[2] for c in bot.select_item.call_args_list], [chosen, chosen])
                bot.planner.choose.assert_not_called()
                bot.brain.ask.assert_not_called()

    def test_open_menu_does_not_consume_forced_defender(self):
        menu = ("Rome", [("Settlers", 21, 100), ("Phalanx", 29, 100)])
        bot = self.forced_bot("defender")
        bot.select_item = Mock(return_value=True)
        with patch("civbot.production.read_menu", return_value=menu), patch("civbot.time.sleep"):
            bot.choose_production(object())
        self.assertIn("Rome", bot.force_defender)

    def test_actual_production_path_verifies_memory_after_selection(self):
        recorder = self.recorder()
        state = SimpleNamespace(cities=lambda me: [{"name": "Rome", "production": 1}],
                                unit_type=lambda code: {"name": "Militia"})
        bot = Bot.__new__(Bot)
        bot.recorder = recorder
        bot.state = None
        bot.snap = Mock(side_effect=[None, None, state])
        bot.my_civ = lambda s: 1
        bot.record_observation = Mock(return_value=observation())
        bot.force_temple = set()
        bot.force_defender = set()
        bot.planner = SimpleNamespace(choose=Mock(return_value="Militia"), decisions={})
        bot.managed = {}
        bot.turns_seen = {"4000 BC"}
        bot.last_year = "4000 BC"
        bot.production_guard = diplomacy.ProgressGuard()
        bot.select_item = Mock(return_value=True)
        bot.grab = Mock(return_value=SimpleNamespace(is_city_screen=lambda: False))
        bot.brain = None
        menu = ("Rome", [("Settlers", 21, 132), ("Militia", 29, 122)])
        with patch("civbot.production.read_menu", side_effect=[menu, None]), patch("civbot.time.sleep"):
            self.assertTrue(bot.choose_production(object()))
        events = self.events(recorder)
        result = next(e for e in events if e["type"] == "action_result")
        self.assertEqual(result["status"], "verified")
        self.assertEqual(result["executed_action"], "Militia")
        self.assertEqual(result["evidence"]["production_code"], 1)

    def test_brain_override_records_model_proposal_before_guard(self):
        bot = Bot.__new__(Bot)
        bot.brain = SimpleNamespace(ask=Mock(return_value=("Settlers", "expand", "model")),
                                    last_result={"raw_choice": "Settlers", "seconds": 1.25})
        bot.strategist = SimpleNamespace(text=lambda: "expand")
        info = dict(size=2, defenders=0, modern=0, supported=0, cap=3, capital=True)
        with patch("civbot.brain.describe_empire", return_value="state"):
            selected = bot.brain_production(None, 1, "Rome", {}, ["Settlers", "Phalanx"], info, "Phalanx")
        self.assertEqual(selected, "Phalanx")
        self.assertEqual(bot.production_trace["proposed_action"], "Settlers")
        self.assertEqual(bot.production_trace["override"], "empty_city_needs_defender")

    def test_fixed_turn_boundary_records_final_state_without_more_game_actions(self):
        bot = Bot.__new__(Bot)
        bot.handle_city_name = Mock(return_value=False)
        bot.handle_unknown_city = Mock(return_value=False)
        bot.diplo_before = None
        bot.grab = Mock(return_value=SimpleNamespace(is_map_view=lambda: True, has_popup=lambda: False))
        bot.track_year = Mock()
        bot.turns_seen = {"4000 BC", "3980 BC", "3960 BC"}
        bot.max_turns = 2
        bot.record_observation = Mock()
        bot.empire_actions = Mock()
        bot.step()
        bot.record_observation.assert_called_once()
        bot.empire_actions.assert_not_called()

    def test_main_finalizes_control_stall_as_technical_stop(self):
        arguments = ["civbot.py", "--runs-dir", str(self.root), "--turns", "2", "--no-wait"]
        with (patch("sys.argv", arguments), patch("civbot.find_or_launch_dosbox", return_value=1),
              patch("civbot.wait_for_map"), patch("civbot.Bot") as constructor):
            constructor.return_value.run.side_effect = BotStop("production_stalled")
            main()
        paths = list(self.root.glob("*/summary.json"))
        self.assertEqual(len(paths), 1)
        summary = json.loads(paths[0].read_text())
        self.assertEqual(summary["reason"], "production_stalled")
        self.assertFalse(summary["terminated"])

    def test_startup_failure_does_not_continue_into_game(self):
        arguments = ["civbot.py", "--runs-dir", str(self.root), "--new-game", "prince", "--no-wait"]
        with (patch("sys.argv", arguments), patch("civbot.find_or_launch_dosbox", return_value=1),
              patch("civbot.start_new_game", return_value=False), patch("civbot.time.sleep"),
              patch("civbot.wait_for_map") as wait, patch("civbot.Bot") as constructor):
            main()
            wait.assert_not_called()
            constructor.assert_not_called()
        summary = json.loads(next(self.root.glob("*/summary.json")).read_text())
        self.assertEqual(summary["reason"], "startup_failed")
