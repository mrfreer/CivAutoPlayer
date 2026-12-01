import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace
from civbot import Bot, BotStop, Frame
from test_menus import screen
import production


class FailureRecoveryTests(unittest.TestCase):
    def test_repeated_announcements_after_map_progress_are_new_encounters(self):
        page=screen('repeated_spaceship_announcement');map_frame=screen('failure_end_turn')
        bot=Bot.__new__(Bot);bot.press=Mock();bot.wait_change=Mock();bot.snapshot=Mock()
        for _ in range(4):
            self.assertTrue(bot.handle_continue(page))
            bot.reset_acknowledgement_on_map(map_frame)
        self.assertEqual(bot.press.call_count,4)

    def test_unfinished_fades_do_not_reset_stuck_announcement_guard(self):
        page=screen('repeated_spaceship_announcement')
        bot=Bot.__new__(Bot);bot.press=Mock();bot.wait_change=Mock();bot.snapshot=Mock()
        with patch('civbot.time.sleep'),patch('civbot.time.monotonic',side_effect=[0,4,12]):
            for _ in range(2):
                self.assertTrue(bot.handle_continue(page))
                bot.reset_acknowledgement_on_map(screen('dimmed_map'))
            with self.assertRaises(BotStop):bot.handle_continue(page)
        self.assertEqual(bot.press.call_count,2)

    def test_saved_idle_screens_have_explicit_actions(self):
        self.assertTrue(screen('failure_end_turn').end_of_turn())
        self.assertEqual(screen('failure_newspaper').continue_prompt(), 'press any key to continue')

    def test_emissary_over_corrupt_map_is_bounded(self):
        f=screen('failure_emissary')
        self.assertIsNotNone(f.emissary_prompt())
        bot=Bot.__new__(Bot);bot.press=Mock();bot.wait_change=Mock();bot.snapshot=Mock()
        bot.wait_change.return_value=False
        self.assertTrue(bot.handle_emissary(f))
        self.assertTrue(bot.handle_emissary(f))
        with self.assertRaises(BotStop):bot.handle_emissary(f)
        self.assertEqual(bot.press.call_count,2)

    def test_emissary_needs_question_and_observed_highlight(self):
        original=screen('failure_emissary')
        for box in [(103,109,224,117),(103,117,224,125)]:
            f=Frame(original.img.copy());f.img.paste((138,138,142),box)
            self.assertIsNone(f.emissary_prompt())
            bot=Bot.__new__(Bot);bot.press=Mock()
            self.assertFalse(bot.handle_emissary(f));bot.press.assert_not_called()

    def test_city_ocr_recovers_only_unique_known_city(self):
        city,items=production.read_menu(screen('failure_production_zimbabwe'))
        self.assertEqual(city,'?imbabwe')
        self.assertIn('Phalanx',[name for name,_,_ in items])
        self.assertEqual(production.resolve_city(city,['Rome','Zimbabwe']),'Zimbabwe')
        self.assertIsNone(production.resolve_city(city,['Zimbabwe','Bimbabwe']))
        self.assertIsNone(production.resolve_city(city,['Rome']))
        self.assertIsNone(production.resolve_city('????????',['Zimbabwe']))

    def test_ambiguous_city_never_changes_production(self):
        bot=Bot.__new__(Bot);bot.press=Mock();bot.snapshot=Mock()
        bot.snap=Mock(return_value=SimpleNamespace(cities=lambda:[dict(name='Zimbabwe'),dict(name='Bimbabwe')]))
        with self.assertRaises(BotStop):bot.choose_production(screen('failure_production_zimbabwe'))
        bot.press.assert_not_called()
        bot.snapshot.assert_called_once()
