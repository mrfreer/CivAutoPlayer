import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import diplomacy
import menus
import production
from civbot import Bot, BotStop, Frame
from test_menus import screen


class GovernmentTests(unittest.TestCase):
    def test_large_government_menu_ignores_panel_text_and_reads_label_variants(self):
        frame = screen('government_idle')
        _, items = menus.read_government_menu(frame)
        self.assertEqual([name for name, _, _ in items],
                         ['Despotism', 'Monarchy', 'Communism', 'Republic', 'Democracy'])
        self.assertEqual(production.highlighted_item(frame, items), 0)

    def test_real_narrow_government_dialog_has_verified_popup_frame(self):
        frame = screen("government")
        self.assertTrue(frame.is_map_view())
        self.assertTrue(frame.has_popup())
        _, items = menus.read_government_menu(frame)
        self.assertEqual([n for n, _, _ in items], ["Despotism", "Monarchy"])
        self.assertEqual(production.highlighted_item(frame, items), 0)

    def test_production_dialog_is_not_a_government_menu(self):
        self.assertIsNone(menus.read_government_menu(screen("production_one_turn")))

    def test_narrow_menu_is_routed_to_popup_before_empire_actions(self):
        frame = screen("government")
        bot = Bot.__new__(Bot)
        bot.grab = Mock(return_value=frame)
        bot.diplo_before = None
        bot.track_year = Mock()
        bot.max_turns = None
        bot.handle_government = Mock(return_value=True)
        bot.handle_popup = Mock()
        bot.empire_actions = Mock()
        bot.handle_unit = Mock()
        bot.step()
        bot.handle_popup.assert_called_once_with(frame)
        bot.empire_actions.assert_not_called()
        bot.handle_unit.assert_not_called()

    def test_government_uses_verified_selector_and_clears_revolution_request(self):
        frame = screen("government")
        bot = Bot.__new__(Bot)
        bot.government_guard = diplomacy.ProgressGuard()
        bot.last_year = "960 BC"
        bot.turns_seen = {"960 BC"}
        bot.select_item = Mock(return_value=True)
        bot.grab = Mock(return_value=screen("production"))
        bot.want_revolution = True
        bot.revolution_done = False
        bot.recorder = SimpleNamespace(event=Mock())
        bot.snap=Mock(return_value=SimpleNamespace(government=lambda me:'Monarchy'))
        bot.my_civ=Mock(return_value=1)
        self.assertTrue(bot.handle_government(frame))
        self.assertEqual(bot.select_item.call_args.args[2], "Monarchy")
        self.assertIs(bot.select_item.call_args.kwargs["reader"], menus.read_government_menu)
        self.assertFalse(bot.want_revolution)
        self.assertTrue(bot.revolution_done)
        bot.recorder.event.assert_called_once_with(
            "government_choice", selected="Monarchy", source="rules", turn=1,
            verified_by='decoded_government')

    def test_closed_menu_with_wrong_government_is_not_success(self):
        bot=Bot.__new__(Bot)
        bot.government_guard=diplomacy.ProgressGuard()
        bot.last_year='1000 BC';bot.turns_seen={1}
        bot.select_item=Mock(return_value=True)
        bot.grab=Mock(return_value=screen('production'))
        bot.snap=Mock(return_value=SimpleNamespace(government=lambda me:'Despotism'))
        bot.my_civ=Mock(return_value=1);bot.snapshot=Mock()
        bot.recorder=SimpleNamespace(event=Mock())
        with patch('civbot.time.sleep'),self.assertRaises(BotStop) as context:
            bot.handle_government(screen('government'))
        self.assertEqual(context.exception.reason,'government_unverified')
        bot.recorder.event.assert_not_called()

    def test_actual_unfocused_dialog_initializes_then_verifies_row_before_enter(self):
        f=screen('government_unfocused')
        items=menus.read_government_menu(f)[1]
        self.assertEqual([n for n,_,_ in items],['Despotism','Monarchy'])
        h=Frame(f.img.copy());px=h.px
        for y in range(92,100):
            for x in range(103,185):
                if px[x,y] in [(154,154,154),(138,138,142)]:px[x,y]=(0,211,223)
        self.assertEqual(production.highlighted_item(h,items),1)
        bot=Bot.__new__(Bot)
        bot.grab=Mock(side_effect=[f,f,h,h]);bot.press=Mock();bot.wait_change=Mock()
        with patch('civbot.time.sleep'):
            self.assertTrue(bot.select_item(f,items,'Monarchy',reader=menus.read_government_menu))
        self.assertEqual([c.args[0] for c in bot.press.call_args_list],['down','enter'])

    def test_unfocused_dialog_without_focus_response_never_gets_enter(self):
        f=screen('government_unfocused');items=menus.read_government_menu(f)[1]
        bot=Bot.__new__(Bot);bot.grab=Mock(return_value=f)
        bot.press=Mock();bot.snapshot=Mock()
        with patch('civbot.time.sleep'),self.assertRaises(BotStop) as context:
            bot.select_item(f,items,'Monarchy',reader=menus.read_government_menu)
        self.assertEqual(context.exception.reason,'government_highlight_unknown')
        bot.press.assert_called_once_with('down')

    def test_science_unfocused_menu_uses_same_verified_focus_recovery(self):
        f=screen('science_unfocused');items=menus.read_science_menu(f)[1]
        h=Frame(f.img.copy());px=h.px;y=items[0][1]
        title=menus.find_text(f,'Science Advisor',ink=(235,235,235))
        left,top,right,bottom=menus.dialog_bounds(f,title[1],title[0])
        for yy in range(y-1,y+7):
            for x in range(left,right):
                if px[x,yy] in [(154,154,154),(138,138,142)]:px[x,yy]=(0,211,223)
        bot=Bot.__new__(Bot);bot.grab=Mock(side_effect=[f,f,h,h])
        bot.press=Mock();bot.wait_change=Mock()
        with patch('civbot.time.sleep'):
            self.assertTrue(bot.select_item(f,items,'Alphabet',reader=menus.read_science_menu))
        self.assertEqual([c.args[0] for c in bot.press.call_args_list],['down','enter'])

    def test_cyan_pixels_outside_dialog_cannot_supply_government_highlight(self):
        f=screen('government_unfocused');items=menus.read_government_menu(f)[1]
        f.img.paste((0,255,255),(220,84,280,92))
        title=menus.find_text(f,'Government',ink=(235,235,235))
        bounds=menus.dialog_bounds(f,title[1],title[0])
        self.assertIsNotNone(production.highlighted_item(f,items))
        self.assertIsNone(production.highlighted_item(f,items,bounds=bounds))

    def test_government_selector_reads_its_own_menu_before_enter(self):
        frame = screen("government")
        menu = menus.read_government_menu(frame)
        reader = Mock(return_value=menu)
        bot = Bot.__new__(Bot)
        bot.grab = Mock(return_value=frame)
        bot.press = Mock()
        bot.wait_change = Mock()
        with (patch("civbot.production.highlighted_item", side_effect=[0, 1]),
              patch("civbot.production.read_menu") as production_reader,
              patch("civbot.time.sleep")):
            self.assertTrue(bot.select_item(frame, menu[1], "Monarchy", reader=reader))
        reader.assert_called_once_with(frame)
        production_reader.assert_not_called()
        self.assertEqual([c.args[0] for c in bot.press.call_args_list], ["down", "enter"])

    def test_stalled_government_choices_are_bounded(self):
        bot = Bot.__new__(Bot)
        bot.last_year = "960 BC"
        bot.government_guard = diplomacy.ProgressGuard(limit=0)
        bot.snapshot = Mock()
        bot.select_item = Mock()
        with self.assertRaises(BotStop) as context:
            bot.handle_government(screen("government"))
        self.assertEqual(context.exception.reason, "government_stalled")
        bot.select_item.assert_not_called()

    def idle_bot(self):
        bot = Bot.__new__(Bot)
        frames = []
        for i in range(3):
            frames.append(SimpleNamespace(
                is_map_view=lambda: True, has_popup=lambda: False,
                panel_lines=lambda: [""] * 8, end_of_turn=lambda: False,
                img=SimpleNamespace(tobytes=Mock(return_value=bytes([i])))))
        bot.grab = Mock(side_effect=frames)
        bot.diplo_before = None
        bot.track_year = Mock()
        bot.max_turns = None
        bot.handle_government = Mock(return_value=False)
        bot.handle_city_name = Mock(return_value=False)
        bot.handle_unknown_city = Mock(return_value=False)
        bot.empire_actions = Mock(return_value=False)
        bot.handle_menus = Mock(return_value=False)
        bot.idle_sig = None
        bot.idle_since = 0
        bot.idle_warned = False
        bot.snapshot = Mock(return_value="idle.png")
        bot.press = Mock()
        bot.recorder = None
        return bot, frames

    def test_map_animation_cannot_reset_idle_timer_or_trigger_blind_enter(self):
        bot, frames = self.idle_bot()
        with patch("civbot.time.time", side_effect=[100, 116, 131]), patch("civbot.time.sleep"):
            bot.step()
            bot.step()
            self.assertTrue(bot.idle_warned)
            with self.assertRaises(BotStop) as context:
                bot.step()
        self.assertEqual(context.exception.reason, "unrecognized_idle_screen")
        bot.press.assert_not_called()
        for frame in frames:
            frame.img.tobytes.assert_not_called()

    def test_known_menu_gets_recovery_attempt_before_idle_failure(self):
        bot, _ = self.idle_bot()
        bot.handle_menus.return_value = True
        with patch("civbot.time.time", side_effect=[100, 116]), patch("civbot.time.sleep"):
            bot.step()
            bot.step()
        self.assertIsNone(bot.idle_sig)
        bot.snapshot.assert_not_called()
        bot.press.assert_not_called()

    def test_actual_year_progress_resets_idle_detection(self):
        bot = Bot.__new__(Bot)
        bot.track_rates = Mock()
        bot.last_year = "960 BC"
        bot.turns_seen = {"960 BC"}
        bot.idle_sig = ("old blank panel",)
        bot.idle_warned = True
        import turn_accounting
        bot.game_clock=turn_accounting.Clock();bot.turns_seen=bot.game_clock
        bot.game_clock.observe(152,-960)
        bot.snap=Mock(return_value=SimpleNamespace(native_turn=153,year=-940))
        bot.record_observation=Mock();bot.recorder=None;bot.max_turns=None
        bot.track_year(SimpleNamespace(px=None))
        self.assertIsNone(bot.idle_sig)
        self.assertFalse(bot.idle_warned)
        self.assertEqual(bot.last_year, "940 BC")


if __name__ == "__main__":
    unittest.main()
