import unittest,tempfile
from unittest.mock import patch,Mock
from types import SimpleNamespace
import civbot

class WhitePixels:
    def __getitem__(self,key):return (255,255,255)

class FreshCivilizationTests(unittest.TestCase):
    def test_recorded_startup_font_selects_egyptian_and_greek(self):
        from PIL import Image
        from pathlib import Path
        from fresh_civilization import choice
        frame=civbot.Frame(Image.open(Path(__file__).parent/'tests/fixtures/tribe-menu.png').convert('RGB'))
        self.assertEqual(choice(frame,'Egyptians'),(72,170))
        self.assertEqual(choice(frame,'Greeks'),(88,170))
        blank=civbot.Frame(Image.new('RGB',(320,200),'white'))
        self.assertIsNone(choice(blank,'Egyptians'))

    def setup_game(self,hit,civilization):
        frame=SimpleNamespace(in_game=lambda:False,is_map_view=lambda:False,px=WhitePixels(),img=Mock())
        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(civbot,'LOG_DIR',tmp), \
             patch.object(civbot,'Frame',return_value=frame), \
             patch.object(civbot.time,'sleep'), \
             patch.object(civbot.winio,'capture'), \
             patch.object(civbot.winio,'focus',return_value=True), \
             patch.object(civbot.winio,'game_running',return_value=True), \
             patch.object(civbot.winio,'key') as key, \
             patch.object(civbot.winio,'click') as click, \
             patch.object(civbot.menus,'find_text',return_value=hit) as find:
            result=civbot.start_new_game(42,'prince',civilization)
            return result,click.call_args_list,find.call_args_list

    def test_requested_tribe_selected_by_visible_label(self):
        result,click,find=self.setup_game((60,100),'Egyptians')
        self.assertTrue(result);self.assertEqual(click[0].args,(42,103,63))
        self.assertEqual(find[0].args[1],'Egyptian')

    def test_missing_tribe_does_not_silently_start_romans(self):
        result,click,_=self.setup_game(None,'Greeks')
        self.assertFalse(result);self.assertFalse(click)

    def test_default_roman_setup_remains_available(self):
        result,click,find=self.setup_game(None,'Romans')
        self.assertTrue(result);self.assertFalse(click);self.assertFalse(find)

if __name__=='__main__':unittest.main()
