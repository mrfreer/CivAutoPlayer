import unittest
from unittest.mock import Mock, patch
from PIL import Image
from civbot import Bot, Frame, BotStop
from screen_replay import replay
from test_menus import FIXTURES, screen


class ScreenReplayTests(unittest.TestCase):
    def test_small_technology_notices_route_to_popup_acknowledgement(self):
        for name in ('technology_notice_14', 'technology_notice_59',
                     'technology_notice_76'):
            with self.subTest(name=name):
                frame = screen(name)
                self.assertTrue(frame.is_map_view())
                self.assertTrue(frame.has_popup())
                bot = Bot.__new__(Bot)
                bot.handle_menus = Mock(return_value=False)
                bot.note_popup_text, bot.press = Mock(), Mock()
                bot.wait_change = Mock(return_value=True)
                bot.verbose = False
                bot.handle_popup(frame)
                bot.press.assert_called_once_with('enter')
                frame.img.paste((138, 138, 142), (80, 80, 160, 110))
                self.assertFalse(frame.is_technology_notice())

    def test_overnight_information_pages_get_one_acknowledgement(self):
        for name in ('newspaper_flash', 'newspaper_extra_variant',
                     'quiz_failure', 'world_ranking'):
            with self.subTest(name=name):
                bot = Bot.__new__(Bot)
                bot.press, bot.wait_change = Mock(), Mock()
                self.assertTrue(bot.handle_continue(screen(name)))
                bot.press.assert_called_once_with('space')

    def test_ranking_requires_both_title_and_civilization_entry(self):
        for box in ((0, 0, 320, 25), (0, 30, 320, 55)):
            frame = screen('world_ranking')
            frame.img.paste((0, 170, 170), box)
            self.assertIsNone(frame.continue_prompt())

    def test_failed_quiz_requires_the_complete_penalty_message(self):
        frame = screen('quiz_failure')
        frame.img.paste((235, 235, 235), (40, 38, 319, 50))
        self.assertIsNone(frame.continue_prompt())

    def test_yellow_parchment_diplomacy_has_readable_answers(self):
        import diplomacy
        frame = screen('diplomacy_yellow')
        self.assertTrue(frame.is_diplomacy())
        rows = diplomacy.options(frame)
        self.assertEqual(diplomacy.peace_choice(frame, rows)[0], 1)
        self.assertIsNotNone(diplomacy.highlighted(frame, rows))
        frame.img.paste((239, 239, 195), (0, 140, 320, 200))
        self.assertFalse(frame.is_diplomacy())

    def test_yellow_parchment_greeting_is_acknowledged(self):
        import diplomacy
        frame = screen('diplomacy_yellow_greeting')
        bot = Bot.__new__(Bot)
        bot.diplo_before = object()
        bot.diplomacy_guard = diplomacy.ProgressGuard()
        bot.press, bot.wait_change = Mock(), Mock()
        self.assertTrue(bot.handle_diplomacy(frame))
        bot.press.assert_called_once_with('space')

    def test_cabinet_newspaper_is_acknowledged_without_written_prompt(self):
        frame = screen('newspaper_government')
        self.assertTrue(frame.is_newspaper())
        self.assertEqual(frame.continue_prompt(), 'newspaper acknowledgement')
        bot = Bot.__new__(Bot)
        bot.press, bot.wait_change = Mock(), Mock()
        self.assertTrue(bot.handle_continue(frame))
        bot.press.assert_called_once_with('space')
        frame.img.paste((235, 235, 235), (0, 0, 320, 36))
        self.assertFalse(frame.is_newspaper())

    def test_successful_quiz_is_acknowledged_only_with_positive_result(self):
        frame = screen('quiz_success')
        bot = Bot.__new__(Bot)
        bot.press, bot.wait_change = Mock(), Mock()
        self.assertTrue(bot.handle_continue(frame))
        bot.press.assert_called_once_with('space')
        frame.img.paste((235, 235, 235), (40, 20, 319, 50))
        bot.press.reset_mock()
        self.assertFalse(bot.handle_continue(frame))
        bot.press.assert_not_called()

    def test_partial_page_waits_then_acknowledges_completed_page(self):
        bot = Bot.__new__(Bot)
        bot.handle_danger, bot.handle_quiz = Mock(return_value=False), Mock(return_value=False)
        bot.handle_diplomacy, bot.handle_menus = Mock(return_value=False), Mock(return_value=False)
        bot.want_change, bot.verbose, bot.recorder = False, False, None
        bot.press, bot.wait_change, bot.snapshot = Mock(), Mock(), Mock()
        with patch('civbot.time.monotonic', return_value=10), patch('civbot.time.sleep'):
            bot.handle_fullscreen(screen('newspaper_partial'))
            bot.press.assert_not_called()
            self.assertEqual(bot.unknown_since, 10)
            bot.handle_fullscreen(screen('newspaper_discovery'))
        bot.press.assert_called_once_with('space')
        self.assertIsNone(bot.unknown_since)
        bot.snapshot.assert_not_called()

    def test_idle_dimmed_map_does_not_require_an_active_unit(self):
        from civbot import UnitInfo
        frame = screen('dimmed_idle_map')
        self.assertFalse(UnitInfo(frame.panel_lines()).valid)
        self.assertTrue(frame.is_dimmed_map())

    def test_entire_labelled_screen_corpus(self):
        report = replay(FIXTURES)
        self.assertTrue(report['passed'], [r for r in report['cases'] if not r['passed']])

    def test_newspaper_gets_one_space_and_a_fresh_screen_wait(self):
        frame = screen('newspaper_discovery')
        bot = Bot.__new__(Bot)
        bot.press, bot.wait_change = Mock(), Mock()
        self.assertTrue(bot.handle_continue(frame))
        bot.press.assert_called_once_with('space')
        bot.wait_change.assert_called_once_with(frame, 1.5)

    def test_unchanged_continue_page_cannot_loop_forever(self):
        frame = screen('newspaper_discovery')
        bot = Bot.__new__(Bot)
        bot.press, bot.wait_change, bot.snapshot = Mock(), Mock(), Mock()
        bot.handle_continue(frame)
        bot.handle_continue(frame)
        with self.assertRaises(BotStop):
            bot.handle_continue(frame)
        self.assertEqual(bot.press.call_count, 2)

    def test_unrelated_screen_never_gets_continue_input(self):
        bot = Bot.__new__(Bot)
        bot.press = Mock()
        self.assertFalse(bot.handle_continue(Frame(Image.new('RGB', (320, 200)))))
        bot.press.assert_not_called()

    def test_fullscreen_controller_routes_the_actual_newspaper(self):
        frame = screen('newspaper_discovery')
        bot = Bot.__new__(Bot)
        bot.handle_danger, bot.handle_quiz = Mock(return_value=False), Mock(return_value=False)
        bot.handle_diplomacy, bot.handle_menus = Mock(return_value=False), Mock(return_value=False)
        bot.press, bot.wait_change = Mock(), Mock()
        bot.handle_fullscreen(frame)
        bot.press.assert_called_once_with('space')


if __name__ == '__main__':
    unittest.main()
