import json
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from PIL import Image
import diplomacy
import menus
import ocr
import production
from civbot import Bot, Frame
from test_menus import screen, FIXTURES


class RuntimeMenuTests(unittest.TestCase):
    def test_science_compound_spacing_does_not_hide_selected_row(self):
        learned = json.loads((FIXTURES / 'runtime-glyphs.json').read_text())
        with patch.dict(ocr._glyphs, learned), patch('ocr.save_glyphs'):
            frame = screen('runtime_science_spacing')
            menu = menus.read_science_menu(frame)
            self.assertEqual(menu[1][0][0], 'Map Making')
            self.assertEqual(production.highlighted_item(frame, menu[1]), 0)

    def test_real_runtime_cache_and_border_glyph_noise_do_not_break_menus(self):
        learned = json.loads((FIXTURES / 'runtime-glyphs.json').read_text())
        for mode in (dict(ocr._glyphs), {**ocr._glyphs, **learned}):
            with patch.dict(ocr._glyphs, mode, clear=True), patch('ocr.save_glyphs'):
                menu = menus.read_government_menu(screen('runtime_government'))
                self.assertEqual([x[0] for x in menu[1]], ['Despotism', 'Monarchy'])
                self.assertTrue(screen('runtime_popup').is_technology_notice())
                science = menus.read_science_menu(screen('runtime_science'))
                self.assertIsNotNone(science)
                self.assertIn('Monarchy', [x[0] for x in science[1]])

    def test_menu_bounds_end_inside_border_even_against_black_unexplored_map(self):
        frame = screen('government')
        self.assertEqual(menus.dialog_bounds(frame, 111, 77), (102, 66, 186, 103))
        self.assertIsNone(menus.dialog_bounds(Frame(Image.new('RGB', (320, 200))), 90, 85))
        # Removing a side frame must not permit reading arbitrary map text.
        frame.img.paste((154, 154, 154), (187, 64, 188, 105))
        self.assertIsNone(menus.dialog_bounds(frame, 111, 77))

    def test_later_diplomacy_themes_are_recognized_without_warm_color_assumptions(self):
        for name in ('runtime_diplomacy_158_211_211', 'runtime_diplomacy_223_223_170',
                     'runtime_diplomacy_239_166_109'):
            frame = screen(name)
            self.assertTrue(frame.is_diplomacy(), name)
            self.assertEqual(diplomacy.options(frame), [])
            bot = Bot.__new__(Bot)
            bot.diplo_before = object()
            bot.diplomacy_guard = diplomacy.ProgressGuard()
            bot.press, bot.wait_change = Mock(), Mock()
            self.assertTrue(bot.handle_diplomacy(frame))
            bot.press.assert_called_once_with('space')

    def test_option_ink_comes_from_bullet_not_a_fixed_black_palette(self):
        frame = screen('conversation')
        px = frame.px
        for y in range(140, 194):
            for x in range(40, 290):
                if px[x, y] == (0, 0, 0):
                    px[x, y] = (0, 36, 117)
        rows = diplomacy.options(frame)
        self.assertEqual(rows, [151, 159, 167])
        self.assertEqual(diplomacy.peace_choice(frame, rows), (0, 'welcome peace'))

    def test_dark_selection_fill_is_not_mistaken_for_text(self):
        frame = screen('conversation')
        px = frame.px
        for y in range(151, 159):
            for x in range(40, 290):
                if px[x, y] == (243, 227, 174):
                    px[x, y] = (20, 50, 80)
        self.assertEqual(diplomacy.highlighted(frame, diplomacy.options(frame)), 0)

    def test_menu_acceptance_wait_ignores_pixels_outside_the_menu(self):
        frame = screen('runtime_production')
        bot = Bot.__new__(Bot)
        bot.grab = Mock(return_value=frame)
        menu = ('Carthage', [('Phalanx', 35, 120)])
        reader = Mock(side_effect=[menu, menu, None])
        with patch('civbot.time.sleep'):
            self.assertTrue(bot.wait_change(frame, menu_reader=reader))
        self.assertEqual(bot.grab.call_count, 2)

    def test_science_handler_uses_verified_reader(self):
        frame = screen('runtime_science')
        bot = Bot.__new__(Bot)
        bot.handle_danger, bot.choose_production, bot.handle_government = (Mock(return_value=False) for _ in range(3))
        bot.want_revolution = False
        bot.lux_pending = bot.tax_pending = bot.brain = None
        bot.strategist = Mock(plan={})
        bot.researching = None
        bot.select_item = Mock(return_value=True)
        self.assertTrue(bot.handle_menus(frame))
        self.assertIs(bot.select_item.call_args.kwargs['reader'], menus.read_science_menu)
