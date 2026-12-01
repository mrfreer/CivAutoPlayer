import unittest
from unittest.mock import Mock
from PIL import Image
from civbot import Bot, Frame
from test_menus import screen


class LateScreenTests(unittest.TestCase):
    def test_power_graph_has_specific_acknowledgement_and_no_outcome(self):
        for name in ('failure_powergraph','failure_powergraph_2','failure_powergraph_3'):
            self.assertEqual(screen(name).continue_prompt(),'civilization power graph')
        f=screen('failure_powergraph')
        self.assertEqual(f.continue_prompt(),'civilization power graph')
        bot=Bot.__new__(Bot);bot.press=Mock();bot.wait_change=Mock()
        self.assertTrue(bot.handle_continue(f))
        bot.press.assert_called_once_with('space')
        self.assertFalse(hasattr(bot,'confirmed_defeat'))
        # Neither the title alone nor the graph's layout alone is sufficient.
        no_title=Frame(f.img.copy());no_title.img.paste((77,77,77),(0,0,320,9))
        self.assertFalse(no_title.is_powergraph())
        no_plot=Frame(f.img.copy());no_plot.img.paste((77,77,77),(0,9,320,200))
        self.assertFalse(no_plot.is_powergraph())
        self.assertFalse(screen('failure_production_overlay').is_powergraph())

    def test_modern_diplomacy_uses_border_structure(self):
        for i in (0, 1, 4, 5, 9):
            with self.subTest(frame=i):
                f = screen(f'late_unknown_{i}')
                self.assertTrue(f.is_diplomacy())
                # Preserve the real panel while removing unrelated leader art.
                f.img.paste((30, 40, 50), (0, 0, 320, 132))
                self.assertTrue(f.is_diplomacy())
                # Flat rails cannot identify a dialog by their colors alone.
                f.img.paste((30, 40, 50), (0, 140, 28, 194))
                self.assertFalse(f.is_diplomacy())

    def test_council_and_corrupt_frames_do_not_get_diplomacy_keys(self):
        for i in (2, 3, 6, 7, 8):
            f = screen(f'late_unknown_{i}')
            self.assertFalse(f.is_diplomacy(), i)
            if i != 2:
                self.assertIsNone(f.continue_prompt(), i)

    def test_spaceship_notice_is_acknowledged_without_outcome(self):
        f = screen('late_unknown_2')
        self.assertEqual(f.continue_prompt(), 'rival spaceship announcement')
        b = Bot.__new__(Bot)
        b.press = Mock()
        b.wait_change = Mock()
        self.assertTrue(b.handle_continue(f))
        b.press.assert_called_once_with('space')
        self.assertFalse(hasattr(b, 'confirmed_defeat'))
        self.assertIsNone(Frame(Image.new('RGB', (320, 200))).continue_prompt())


if __name__ == '__main__':
    unittest.main()
