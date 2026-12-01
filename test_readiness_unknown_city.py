import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from PIL import Image
from civbot import Bot, BotStop, Frame, UnitInfo
import menus


class UnknownCityReadinessTests(unittest.TestCase):
    def frame(self):
        return Frame(Image.open(Path(__file__).parent/'tests/fixtures/readiness_unknown_city.png')
                     .convert('RGB').resize((320,200),0))

    def bot(self):
        b=Bot.__new__(Bot);b.turns_seen={123};b.recorder=Mock()
        b.press=Mock();b.snapshot=Mock();b.should_stop=Mock(return_value=False)
        b.unit_readiness_wait=(123,0);b.selection_lease=object()
        return b

    def test_recorded_timeout_is_a_dialog_not_a_unit_transition(self):
        f=self.frame();b=self.bot()
        self.assertTrue(UnitInfo(f.panel_lines()).valid)
        self.assertEqual(menus.unknown_city_dialog(f),{'name':'Caesarea'})
        self.assertTrue(f.has_popup())
        self.assertEqual(b.wait_unit_readiness(f,UnitInfo(f.panel_lines()),None,1)[-1],'scene_changed')
        self.assertIsNone(b.unit_readiness_wait)
        b.press.assert_not_called()

    def test_exact_title_and_intact_input_border_required(self):
        f=self.frame();f.img.putpixel((66,88),(235,235,235))
        self.assertIsNone(menus.unknown_city_dialog(f))
        with patch('menus.ocr.read_line',return_value='City Name...'):
            self.assertIsNone(menus.unknown_city_dialog(self.frame()))

    def test_step_cancels_once_before_any_unit_or_empire_action(self):
        f=self.frame();clear=self.frame();clear.img.paste((0,0,0),(64,78,289,103))
        b=self.bot();b.grab=Mock(side_effect=[f,clear])
        b.handle_unit=Mock();b.empire_actions=Mock()
        with patch('civbot.time.sleep'):b.step()
        b.press.assert_called_once_with('esc')
        b.handle_unit.assert_not_called();b.empire_actions.assert_not_called()
        self.assertIsNone(b.selection_lease);self.assertIsNone(b.unit_readiness_wait)

    def test_unchanged_dialog_stops_without_repeated_keys(self):
        f=self.frame();b=self.bot();b.grab=Mock(return_value=f)
        with patch('civbot.time.sleep'),self.assertRaisesRegex(BotStop,'unknown_city_cancel_stalled'):
            b.handle_unknown_city(f)
        b.press.assert_called_once_with('esc')
        self.assertEqual(b.grab.call_count,10)

    def test_rejected_lookup_returns_failure_without_clicking_a_city(self):
        f=self.frame();clear=self.frame();clear.img.paste((0,0,0),(64,78,289,103))
        b=self.bot();b.game_menu=Mock(return_value=True);b.grab=Mock(side_effect=[f,f,clear])
        with patch('civbot.time.sleep'),patch('civbot.winio.type_text'),patch('civbot.winio.click') as click, \
                patch('civbot.confirmation_guard.context',return_value=['find_city','Caesarea']):
            self.assertFalse(b.open_city(f,'Caesarea',verify_position=True))
        self.assertEqual([c.args[0] for c in b.press.call_args_list],['enter','esc'])
        click.assert_not_called()


if __name__=='__main__':unittest.main()
