import unittest
from unittest.mock import Mock,patch
from PIL import Image
from civbot import Bot,BotStop,Frame
from test_menus import screen
import diplomacy
import scene_recognition


class OvernightSceneTests(unittest.TestCase):
    def bot(self):
        b=Bot.__new__(Bot)
        b.press=Mock();b.wait_change=Mock();b.snapshot=Mock()
        b.handle_emissary=Mock(return_value=False);b.handle_menus=Mock(return_value=False)
        b.note_popup_text=Mock();b.verbose=False;b.recorder=None
        return b

    def test_both_idle_cases_are_completed_technology_popups(self):
        for name in ('overnight_notice_mapmaking','overnight_notice_french'):
            with self.subTest(name=name):
                f=screen(name);b=self.bot()
                self.assertTrue(f.is_technology_notice());self.assertTrue(f.has_popup())
                b.handle_popup(f)
                b.press.assert_called_once_with('enter')

    def test_notice_requires_known_advance_and_take_line(self):
        f=screen('overnight_notice_mapmaking')
        for box in ((82,84,151,93),(82,93,151,101)):
            bad=Frame(f.img.copy());bad.img.paste((154,154,154),box)
            self.assertFalse(bad.is_technology_notice())

    def test_stuck_notice_retries_are_bounded_despite_map_animation(self):
        b=self.bot();f=screen('overnight_notice_mapmaking')
        b.handle_popup(f)
        f.img.paste('purple',(200,20,300,80));b.handle_popup(f)
        with self.assertRaisesRegex(BotStop,'technology_notice_stalled'):b.handle_popup(f)
        self.assertEqual(b.press.call_count,2)

    def test_idle_failures_route_through_popup_handler_before_idle_timer(self):
        for name in ('overnight_notice_mapmaking','overnight_notice_french'):
            b=self.bot();b.grab=Mock(return_value=screen(name));b.diplo_before=None
            b.step()
            b.press.assert_called_once_with('enter')
            self.assertIsNone(b.idle_sig)

    def test_fullscreen_diplomacy_routes_before_unknown_timeout(self):
        for name in ('overnight_diplomacy_lincoln','overnight_diplomacy_alexander'):
            b=self.bot();b.grab=Mock(return_value=screen(name));b.diplo_before=None
            b.handle_danger=Mock(return_value=False);b.handle_quiz=Mock(return_value=False)
            b.handle_diplomacy=Mock(return_value=True)
            b.step()
            b.handle_diplomacy.assert_called_once()
            self.assertIsNone(b.unknown_since)

    def test_dense_diplomacy_keeps_real_options_and_highlight(self):
        for name in ('overnight_diplomacy_lincoln','overnight_diplomacy_alexander'):
            f=screen(name)
            self.assertTrue(f.is_diplomacy())
            self.assertEqual(diplomacy.options(f),[175,183])
            self.assertEqual(diplomacy.highlighted(f,[175,183]),0)
            self.assertEqual(diplomacy.peace_choice(f,[175,183])[0],1)

    def test_dense_diplomacy_still_requires_decorated_rails(self):
        for name in ('overnight_diplomacy_lincoln','overnight_diplomacy_alexander'):
            f=screen(name);f.img.paste((195,146,97),(0,140,28,194))
            self.assertFalse(f.is_diplomacy())

    def test_both_welcome_fonts_are_acknowledgements_without_options(self):
        for name in ('overnight_greeting_roman','overnight_greeting_indian'):
            f=screen(name);b=self.bot()
            self.assertEqual(scene_recognition.informational(f),'leader welcome acknowledgement')
            self.assertEqual(diplomacy.options(f),[])
            self.assertTrue(b.handle_continue(f))
            b.press.assert_called_once_with('space')

    def test_partial_greeting_or_missing_second_line_is_not_acknowledged(self):
        for box in ((120,144,150,152),(40,160,235,175)):
            f=screen('overnight_greeting_roman');f.img.paste('black',box)
            self.assertIsNone(scene_recognition.informational(f))

    def test_animated_portraits_cannot_reset_welcome_retry_limit(self):
        b=self.bot();f=screen('overnight_greeting_roman')
        b.handle_continue(f)
        f.img.paste('purple',(0,0,320,100));b.handle_continue(f)
        f.img.paste('green',(0,0,320,100))
        with self.assertRaisesRegex(BotStop,'acknowledgement_stalled'):b.handle_continue(f)
        self.assertEqual(b.press.call_count,2)

    def test_founding_skips_once_then_waits_beyond_generic_three_second_timeout(self):
        b=self.bot();f=screen('overnight_founding')
        self.assertEqual(scene_recognition.informational(f),'city founding animation')
        with patch('civbot.time.monotonic',side_effect=[0,4,19,21]),patch('civbot.time.sleep'):
            for _ in range(3):self.assertTrue(b.handle_continue(f))
            with self.assertRaisesRegex(BotStop,'founding_animation_stalled'):b.handle_continue(f)
        b.press.assert_called_once_with('space')

    def test_founding_title_survives_unknown_city_name_but_requires_founded_word(self):
        f=screen('overnight_founding');f.img.paste('black',(62,4,110,15))
        self.assertEqual(scene_recognition.informational(f),'city founding animation')
        f.img.paste('black',(113,4,185,15))
        self.assertIsNone(scene_recognition.informational(f))

    def test_neither_plain_text_free_fill_nor_choices_get_scene_acknowledgement(self):
        for f in (Frame(Image.new('RGB',(320,200),'purple')),
                  screen('overnight_diplomacy_lincoln'),screen('overnight_diplomacy_alexander')):
            self.assertIsNone(scene_recognition.informational(f))

    def test_fullscreen_routes_saved_greeting_to_acknowledgement(self):
        b=self.bot();b.handle_danger=Mock(return_value=False);b.handle_quiz=Mock(return_value=False)
        b.handle_diplomacy=Mock(return_value=False)
        b.handle_fullscreen(screen('overnight_greeting_roman'))
        b.press.assert_called_once_with('space')


if __name__=='__main__':unittest.main()
