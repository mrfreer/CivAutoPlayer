import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from PIL import Image
from civbot import Bot,BotStop,Frame
import production

class ProductionClosureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frame=Frame(Image.open(Path(__file__).parent/'tests/fixtures/delphi-production-stalled.png').convert('RGB').resize((320,200),Image.Resampling.NEAREST))
        cls.menu=production.read_menu(cls.frame)

    def setup_bot(self):
        b=Bot.__new__(Bot)
        s=SimpleNamespace(cities=lambda *a:[dict(name='Delphi',production=2)],unit_type=lambda code:dict(name='Phalanx'))
        b.snap=Mock(return_value=s);b.my_civ=Mock(return_value=6)
        b.recorder=Mock();b.snapshot=Mock();b.press=Mock()
        return b,s

    def test_actual_stalled_screen_has_correct_city_and_highlight(self):
        self.assertEqual(self.menu[0],'DELPHI')
        self.assertEqual(self.menu[1][production.highlighted_item(self.frame,self.menu[1])][0],'Phalanx')

    @patch('civbot.time.sleep')
    def test_ignored_escape_uses_space_only_on_verified_committed_choice(self,sleep):
        b,s=self.setup_bot()
        done=SimpleNamespace(is_city_screen=lambda:False,is_map_view=lambda:True,has_popup=lambda:False)
        b.grab=Mock(side_effect=[self.frame]*10+[done,done])
        with patch('civbot.production.read_menu',side_effect=lambda f:self.menu if f is self.frame else None):
            after,remaining=b.close_committed_production(self.frame,'Delphi','Phalanx')
        self.assertIs(after,done);self.assertIsNone(remaining)
        self.assertEqual([c.args[0] for c in b.press.call_args_list],['esc','space'])
        self.assertEqual(b.grab.call_count,12)

    @patch('civbot.time.sleep')
    def test_unresponsive_menu_stays_failure_after_bounded_recovery(self,sleep):
        b,s=self.setup_bot();b.grab=Mock(return_value=self.frame)
        with patch('civbot.production.read_menu',return_value=self.menu):
            _,remaining=b.close_committed_production(self.frame,'Delphi','Phalanx')
        self.assertIsNotNone(remaining)
        self.assertEqual(b.press.call_count,2);self.assertEqual(b.grab.call_count,20)
        b.snapshot.assert_called_once()

    def test_mismatched_memory_or_wrong_highlight_never_gets_confirmation(self):
        for city,pick in [('Delphi','Militia'),('Athens','Phalanx')]:
            b,s=self.setup_bot()
            with patch('civbot.production.read_menu',return_value=self.menu):
                b.close_committed_production(self.frame,city,pick)
            b.press.assert_not_called()

    @patch('civbot.time.sleep')
    def test_blank_repaint_is_not_success_or_permission_for_space(self,sleep):
        b,s=self.setup_bot()
        blank=SimpleNamespace(is_city_screen=lambda:False,is_map_view=lambda:False)
        b.grab=Mock(return_value=blank)
        with patch('civbot.production.read_menu',side_effect=lambda f:self.menu if f is self.frame else None):
            with self.assertRaisesRegex(BotStop,'production_departure_unverified'):
                b.close_committed_production(self.frame,'Delphi','Phalanx')
        b.press.assert_called_once_with('esc')

if __name__=='__main__':unittest.main()
