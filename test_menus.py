from pathlib import Path
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PIL import Image

import diplomacy
import production
from civbot import Bot, Frame


FIXTURES = Path(__file__).parent / "tests" / "fixtures"


def screen(name):
    with Image.open(FIXTURES / (name + ".png")) as img:
        return Frame(img.convert("RGB").resize((320, 200), 0))


class MenuRegressionTests(unittest.TestCase):
    def test_damaged_unit_row_requires_four_actual_letters(self):
        original=production.ocr.read_line
        def damaged(px,x0,x1,y,**kwargs):
            if x0>=80 and y==21 and 'ink' not in kwargs:
                return 'D   ?40 turns, ADM:0/1/1)'
            return original(px,x0,x1,y,**kwargs)
        with patch('production.ocr.read_line',side_effect=damaged):
            city,items=production.read_menu(screen('failure_production_overlay'))
        self.assertEqual(city,'Nicopolis')
        self.assertNotIn('Diplomat',[row[0] for row in items])

    def test_obscured_turn_delimiters_preserve_title_rows_and_highlight(self):
        f=screen('failure_production_overlay');city,items=production.read_menu(f)
        self.assertEqual(city,'Nicopolis')
        self.assertEqual(items[:4], [('Settlers',21,94),('Militia',29,94),('Phalanx',37,94),('Chariot',45,126)])
        current=production.highlighted_item(f,items)
        self.assertEqual(items[current][0],'Phalanx')
        target=next(i for i,row in enumerate(items) if row[0]=='Temple')
        self.assertEqual(production.navigation_steps(items,current,target),4)
        bot=Bot.__new__(Bot);bot.press=Mock();bot.wait_change=Mock();bot.grab=Mock(return_value=f)
        with patch('civbot.time.sleep'):
            self.assertTrue(bot.select_item(f,items,'Phalanx'))
        bot.press.assert_called_once_with('enter')

    def test_production_title_survives_unreadable_first_row(self):
        city, items = production.read_menu(screen('production_obscured_first_row'))
        self.assertEqual(city, 'Caesarea')
        self.assertIn('Phalanx', [name for name, _, _ in items])

    def test_unreadable_production_title_never_gets_default_enter(self):
        bot = Bot.__new__(Bot)
        bot.press, bot.snapshot = Mock(), Mock()
        with patch('civbot.production.read_menu', return_value=(None, [('Militia', 29, 100)])):
            with self.assertRaises(KeyboardInterrupt):
                bot.choose_production(object())
        bot.press.assert_not_called()
        bot.snapshot.assert_called_once()

    def test_partial_conversation_waits_for_text_before_selecting(self):
        complete = screen('conversation_greek')
        partial = Frame(complete.img.copy())
        partial.img.paste((195, 162, 121), (49, 151, 290, 159))
        bot = Bot.__new__(Bot)
        bot.diplo_before = object()
        bot.diplo_shots, bot.diplo_answers = [], []
        bot.diplomacy_guard = diplomacy.ProgressGuard()
        bot.grab = Mock(side_effect=[complete, complete, complete, complete,
                                    SimpleNamespace(is_diplomacy=lambda: False)])
        bot.press, bot.wait_change = Mock(), Mock()
        bot.snapshot = Mock(return_value='diplomacy.png')
        with patch('civbot.time.sleep'):
            self.assertTrue(bot.handle_diplomacy(partial))
        bot.press.assert_called_once_with('enter')
        self.assertEqual(bot.diplo_answers, ['welcome peace'])

    def test_persistent_unknown_conversation_still_stops_without_input(self):
        partial = screen('conversation_greek')
        partial.img.paste((195, 162, 121), (49, 151, 290, 159))
        bot = Bot.__new__(Bot)
        bot.diplo_before = object()
        bot.diplomacy_guard = diplomacy.ProgressGuard()
        bot.grab = Mock(return_value=partial)
        bot.press, bot.snapshot = Mock(), Mock()
        with patch('civbot.time.sleep'), self.assertRaises(KeyboardInterrupt):
            bot.handle_diplomacy(partial)
        bot.press.assert_not_called()
        bot.snapshot.assert_called_once_with('diplomacy_unknown', frame=partial)

    def test_diplomacy_acknowledgement_text_is_not_a_choice_menu(self):
        frame = screen('diplomacy_ack')
        self.assertEqual(diplomacy.options(frame), [])
        bot = Bot.__new__(Bot)
        bot.diplo_before = object()
        bot.diplomacy_guard = diplomacy.ProgressGuard()
        bot.press, bot.wait_change = Mock(), Mock()
        self.assertTrue(bot.handle_diplomacy(frame))
        bot.press.assert_called_once_with('space')
    def test_small_menu_keeps_rows_with_partly_unreadable_turn_counts(self):
        _, items = production.read_menu(screen('production_small'))
        names = [n for n, _, _ in items]
        self.assertIn('MarketPlace', names)
        self.assertIn('Library', names)
        self.assertIn('Courthouse', names)
        self.assertEqual(items[production.highlighted_item(screen('production_small'), items)][0], 'Great Wall')

    def test_conversation_chooses_peace_not_military_proposal(self):
        frame = screen("conversation")
        rows = diplomacy.options(frame)
        self.assertEqual(rows, [151, 159, 167])
        self.assertEqual(diplomacy.peace_choice(frame, rows), (0, "welcome peace"))
        self.assertEqual(diplomacy.highlighted(frame, rows), 0)

    def test_observed_diplomatic_fonts_all_recognise_welcome(self):
        for name in ('conversation_egypt', 'conversation_china', 'conversation_mongol'):
            with self.subTest(name=name):
                frame = screen(name)
                rows = diplomacy.options(frame)
                self.assertEqual(rows, [151, 159, 167])
                self.assertEqual(diplomacy.peace_choice(frame, rows), (0, 'welcome peace'))
                self.assertEqual(diplomacy.highlighted(frame, rows), 0)

    def test_unknown_text_in_each_font_does_not_default_to_peace(self):
        for name in ('conversation_egypt', 'conversation_china', 'conversation_mongol'):
            frame = screen(name)
            frame.img.paste((195, 162, 121), (49, 151, 290, 159))
            self.assertIsNone(diplomacy.peace_choice(frame, [151, 159, 167]))

    def test_tribute_demand_accepts_second_answer(self):
        frame = screen("tribute")
        rows = diplomacy.options(frame)
        self.assertEqual(len(rows), 2)
        self.assertEqual(diplomacy.peace_choice(frame, rows)[0], 1)

    def test_active_aggressive_campaign_rejects_verified_agreements(self):
        frame=screen('campaign_peace_treaty');rows=diplomacy.options(frame)
        bot=Bot.__new__(Bot);bot.bot_profile='army-aggressive'
        bot.campaign=SimpleNamespace(phase='assembly',members={1:{'role':'attacker'},2:{'role':'attacker'},3:{'role':'escort'}})
        self.assertEqual(bot.diplomacy_choice(frame,rows)[0],0)
        bot.bot_profile='builder'
        self.assertEqual(bot.diplomacy_choice(frame,rows)[0],1)
        bot.bot_profile='army-aggressive';bot.campaign.phase='retreat'
        self.assertEqual(bot.diplomacy_choice(frame,rows)[0],1)
        bot.campaign.phase='assembly';bot.campaign.members={}
        self.assertEqual(bot.diplomacy_choice(frame,rows)[0],0)
        self.assertEqual(diplomacy.campaign_choice(screen('tribute'),diplomacy.options(screen('tribute')))[0],0)

    def test_portrait_animation_does_not_reset_guard(self):
        frame = screen("conversation")
        animated = Frame(frame.img.copy())
        animated.img.paste((0, 0, 0), (100, 10, 200, 100))
        guard = diplomacy.ProgressGuard()
        self.assertTrue(guard.allow(diplomacy.signature(frame)))
        self.assertTrue(guard.allow(diplomacy.signature(animated)))
        self.assertFalse(guard.allow(diplomacy.signature(frame)))
        self.assertTrue(guard.allow(diplomacy.signature(screen("tribute"))))

    def test_unknown_three_choice_menu_has_no_default_answer(self):
        frame = screen("conversation")
        frame.img.paste((195, 162, 121), (49, 151, 290, 159))
        self.assertIsNone(diplomacy.peace_choice(frame, [151, 159, 167]))

    def test_production_guard_distinguishes_later_turns(self):
        guard = diplomacy.ProgressGuard()
        self.assertTrue(guard.allow(("4000 BC", "Rome", "Phalanx")))
        self.assertTrue(guard.allow(("4000 BC", "Rome", "Phalanx")))
        self.assertFalse(guard.allow(("4000 BC", "Rome", "Phalanx")))
        self.assertTrue(guard.allow(("3900 BC", "Rome", "Phalanx")))

    def test_captured_production_highlight_is_settlers(self):
        frame = screen("production")
        city, items = production.read_menu(frame)
        self.assertEqual(city, "Rome")
        self.assertEqual(items[production.highlighted_item(frame, items)][0], "Settlers")

    def test_one_turn_failure_screenshot_includes_highlighted_militia(self):
        frame = screen("production_one_turn")
        city, items = production.read_menu(frame)
        self.assertEqual(city, "Rome")
        self.assertEqual([n for n, _, _ in items][:3], ["Settlers", "Militia", "Phalanx"])
        self.assertEqual([y for _, y, _ in items][:3], [21, 29, 37])
        self.assertEqual(items[production.highlighted_item(frame, items)][0], "Militia")

    def test_singular_and_plural_turns_in_both_fonts(self):
        for text in ("(1 turn, ADM:1/1/1)", "(20 turns)", "(? turn)"):
            self.assertIsNotNone(production.ITEM_RE.search(text))
        for text in ("(1 TURN)", "(20 TURNS)", "(? TURN)"):
            self.assertIsNotNone(production.SMALL_RE.search(text))

    def test_missing_row_still_counts_as_an_arrow_step(self):
        for pitch in (8, 6):
            items = production.MenuItems([("Settlers", 21, 100),
                                          ("Phalanx", 21 + 2 * pitch, 100)], pitch=pitch)
            self.assertEqual(production.navigation_steps(items, 0, 1), 2)
            self.assertEqual(production.navigation_steps(items, 1, 0), -2)

    def test_unrecognised_highlight_does_not_bleed_into_previous_row(self):
        frame = screen("production_one_turn")
        _, all_items = production.read_menu(frame)
        # Simulate a future OCR failure on the selected row. Its cyan bar
        # must not get attributed to Settlers merely because the gap grew.
        partial = production.MenuItems([it for it in all_items if it[0] != "Militia"])
        self.assertIsNone(production.highlighted_item(frame, partial))

    def test_one_turn_militia_to_phalanx_needs_one_down_then_enter(self):
        frame = screen("production_one_turn")
        city, items = production.read_menu(frame)
        bot = Bot.__new__(Bot)
        bot.press = Mock()
        bot.grab = Mock(return_value=frame)
        bot.wait_change = Mock()
        with (patch("civbot.production.highlighted_item", side_effect=[1, 2]),
              patch("civbot.production.read_menu", return_value=(city, items)),
              patch("civbot.time.sleep")):
            self.assertTrue(bot.select_item(frame, items, "Phalanx"))
        self.assertEqual([c.args[0] for c in bot.press.call_args_list], ["down", "enter"])

    def test_navigation_skips_unrecognised_row_using_two_arrows(self):
        items = production.MenuItems([("Settlers", 21, 100), ("Phalanx", 37, 100)])
        bot = Bot.__new__(Bot)
        bot.press = Mock()
        bot.grab = Mock(return_value=object())
        bot.wait_change = Mock()
        with (patch("civbot.production.highlighted_item", side_effect=[0, 1]),
              patch("civbot.production.read_menu", return_value=("Rome", items)),
              patch("civbot.time.sleep")):
            self.assertTrue(bot.select_item(object(), items, "Phalanx"))
        self.assertEqual([c.args[0] for c in bot.press.call_args_list], ["down", "down", "enter"])

    def test_failed_arrow_keys_do_not_confirm_wrong_build(self):
        frame = screen("production")
        _, items = production.read_menu(frame)
        bot = Bot.__new__(Bot)
        bot.press = Mock()
        bot.grab = Mock(return_value=frame)
        with patch("civbot.time.sleep"):
            self.assertFalse(bot.select_item(frame, items, "Phalanx"))
        self.assertEqual([call.args[0] for call in bot.press.call_args_list], ["down", "down"])

    def test_unrelated_ocr_row_change_does_not_reject_verified_target(self):
        before = production.MenuItems([('Militia', 21, 100), ('Temple', 37, 100)])
        after = production.MenuItems([('Militia', 21, 100), ('Phalanx', 29, 100),
                                      ('Temple', 37, 100)])
        bot = Bot.__new__(Bot)
        bot.press = Mock()
        bot.grab = Mock(return_value=object())
        bot.wait_change = Mock()
        with patch('civbot.production.highlighted_item', side_effect=[0, 2]), \
                patch('civbot.production.read_menu', return_value=('Rome', after)), \
                patch('civbot.time.sleep'):
            self.assertTrue(bot.select_item(object(), before, 'Temple'))
        self.assertEqual(bot.press.call_args.args[0], 'enter')

    def test_stalled_diplomacy_stops_before_any_further_input(self):
        frame = screen("conversation")
        bot = Bot.__new__(Bot)
        bot.diplo_before = object()
        bot.diplomacy_guard = diplomacy.ProgressGuard(limit=0)
        bot.press = Mock()
        bot.snapshot = Mock()
        with self.assertRaises(KeyboardInterrupt):
            bot.handle_diplomacy(frame)
        bot.press.assert_not_called()


if __name__ == "__main__":
    unittest.main()
