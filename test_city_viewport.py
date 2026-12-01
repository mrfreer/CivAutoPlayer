import unittest
from city_viewport import locate

class CityViewportTests(unittest.TestCase):
    def obscured_rome(self):
        from PIL import Image
        from pathlib import Path
        from civbot import Frame
        with Image.open(Path(__file__).parent/'tests/fixtures/expansion_rome_obscured.png') as im:
            return Frame(im.convert('RGB').resize((320,200),0))

    def test_recorded_expansion_failure_has_exact_center_label_but_no_sprite(self):
        from city_viewport import centered_label
        f=self.obscured_rome()
        self.assertFalse(f.is_city_tile(7,6))
        self.assertEqual(centered_label(f,'Rome'),(7,6))
        self.assertIsNone(centered_label(f,'Caesarea'))
        f.img.paste((0,0,0),(160,120,240,128))
        self.assertIsNone(centered_label(f,'Rome'))

    def test_neighboring_name_does_not_authorize_center_click(self):
        from city_viewport import centered_label
        f=self.obscured_rome();label=f.img.crop((160,120,240,128))
        f.img.paste((0,0,0),(160,120,240,128));f.img.paste(label,(176,120))
        self.assertIsNone(centered_label(f,'Rome'))

    def test_open_city_uses_label_and_still_verifies_opened_city_identity(self):
        from types import SimpleNamespace
        from unittest.mock import Mock,patch
        from civbot import Bot,MAP_X,MAP_Y,TILE
        for opened_name,expected in [('Rome',True),('Caesarea',False)]:
            b=Bot.__new__(Bot);b.hwnd=1;b.turns_seen={76}
            b.game_menu=Mock(return_value=True);b.press=Mock();b.snapshot=Mock()
            f=self.obscured_rome()
            opened=SimpleNamespace(is_city_screen=lambda:True,city_roster_title=lambda:opened_name)
            b.grab=Mock(side_effect=[f,f,f]+[opened]*15)
            b.snap=Mock(return_value=SimpleNamespace(cities=lambda me:[dict(name=opened_name)]))
            b.my_civ=Mock(return_value=1)
            with patch('civbot.time.sleep'),patch('civbot.winio.type_text'), \
                    patch('civbot.confirmation_guard.context',side_effect=[['find_city','Rome'],['map']]), \
                    patch('civbot.winio.click') as click:
                self.assertEqual(b.open_city(f,'Rome',verify_position=True),expected)
            click.assert_called_once_with(1,MAP_X+TILE*7+8,MAP_Y+TILE*6+8)

    def test_recorded_london_visit_targets_london_not_birmingham(self):
        from PIL import Image
        from pathlib import Path
        from civbot import Frame,COLS,ROWS
        with Image.open(Path(__file__).parent/'tests/fixtures/campaign_london_shifted.png') as im:
            f=Frame(im.convert('RGB').resize((320,200),0))
        visible={(x,y) for x in range(COLS) for y in range(ROWS) if f.is_city_tile(x,y)}
        cities=[dict(x=x,y=y) for x,y in [(42,29),(50,25),(49,29),(39,31),(53,30),(42,32),(45,30),(45,27)]]
        self.assertEqual(locate(visible,cities,cities[1],COLS,ROWS),(4,1))

    def test_shifted_target_not_screen_center(self):
        cities=[dict(x=50,y=25),dict(x=49,y=29),dict(x=53,y=30)]
        self.assertEqual(locate({(4,1),(3,5),(7,6)},cities,cities[0]),(4,1))

    def test_insufficient_or_conflicting_anchors_rejected(self):
        cities=[dict(x=50,y=25),dict(x=49,y=29),dict(x=53,y=30)]
        self.assertIsNone(locate({(4,1)},cities,cities[0]))
        self.assertIsNone(locate({(4,1),(3,5),(7,6),(0,0)},cities,cities[0]))

    def test_ambiguous_translation_rejected(self):
        cities=[dict(x=x,y=y) for dx in (0,5) for x,y in [(1+dx,1),(2+dx,2),(3+dx,4)]]
        target=dict(x=10,y=5);cities.append(target)
        self.assertIsNone(locate({(1,1),(2,2),(3,4)},cities,target))

    def test_world_wrap(self):
        cities=[dict(x=79,y=5),dict(x=1,y=6),dict(x=2,y=8)]
        self.assertEqual(locate({(1,1),(3,2),(4,4)},cities,cities[0]),(1,1))
