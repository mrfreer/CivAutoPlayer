import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
import confirmation_guard
import menus
from civbot import Bot, BotStop
from test_menus import screen


class CityNameTests(unittest.TestCase):
    def bot(self):
        b=Bot.__new__(Bot);b.turns_seen={1};b.recorder=Mock()
        b.press=Mock();b.wait_change=Mock();b.snapshot=Mock()
        b.snap=Mock(return_value=SimpleNamespace(cities=lambda:[dict(name='Outpost 1')]))
        b.grab=Mock(return_value=screen('city_name_identity_stop'))
        return b

    def test_real_failure_is_popup_not_playable_unit(self):
        f=screen('city_name_identity_stop')
        self.assertTrue(f.is_map_view())
        self.assertEqual(menus.city_name_dialog(f),dict(name=''))
        self.assertTrue(f.has_popup())
        self.assertEqual(confirmation_guard.context(f),['city_name',''])

    def test_exact_title_and_closed_input_are_required(self):
        f=screen('city_name_identity_stop');f.img.putpixel((88,95),(235,235,235))
        self.assertIsNone(menus.city_name_dialog(f))
        f=screen('city_name_identity_stop')
        with patch('menus.ocr.read_line',return_value='Where is my city'):
            self.assertIsNone(menus.city_name_dialog(f))
        self.assertIsNone(menus.city_name_dialog(screen('enter_guard_ocean_map')))

    def test_blank_input_gets_unique_verified_name_then_one_confirmation(self):
        b=self.bot()
        with patch('menus.city_name_dialog',side_effect=[dict(name=''),dict(name='Outpost 2')]),patch('civbot.winio.type_text') as typing,patch('civbot.time.sleep'):
            self.assertTrue(b.handle_city_name(b.grab.return_value))
        typing.assert_called_once_with('Outpost 2');b.press.assert_called_once_with('enter')
        self.assertEqual(b.recorder.event.call_args.kwargs['name'],'Outpost 2')

    def test_existing_name_is_preserved(self):
        b=self.bot()
        with patch('menus.city_name_dialog',return_value=dict(name='Antium')),patch('civbot.winio.type_text') as typing:
            self.assertTrue(b.handle_city_name(b.grab.return_value))
        typing.assert_not_called();b.press.assert_called_once_with('enter')

    def test_failed_typing_does_not_confirm_blank_input(self):
        b=self.bot()
        with patch('menus.city_name_dialog',return_value=dict(name='')),patch('civbot.winio.type_text'),patch('civbot.time.sleep'):
            with self.assertRaisesRegex(BotStop,'city_name_text_unverified'):
                b.handle_city_name(b.grab.return_value)
        b.press.assert_not_called()

    def test_name_dialog_is_handled_before_unit_identification_in_step(self):
        b=self.bot();b.handle_unit=Mock()
        with patch('menus.city_name_dialog',return_value=dict(name='Antium')):
            b.step()
        b.handle_unit.assert_not_called();b.press.assert_called_once_with('enter')

    def test_unchanged_confirmation_stays_bounded(self):
        g=confirmation_guard.Guard()
        for _ in range(2):self.assertTrue(g.allow(['city_name','Outpost 2'],'same'))
        self.assertFalse(g.allow(['city_name','Outpost 2'],'same'))


if __name__=='__main__':unittest.main()
