"""Controlled screen-to-order tests using the game's actual hut sprite, not drawn detector pixels."""
import unittest
from pathlib import Path
from types import SimpleNamespace
from PIL import Image
import exploration
import huts
from civbot import Bot, MAP_X, MAP_Y, TILE, COLS, ROWS, DIRS


class AggressiveHutTests(unittest.TestCase):
    def test_live_map_alignment_detects_both_huts_without_flagging_city_or_terrain(self):
        image=Image.open(Path(__file__).parent/'tests/fixtures/live-hut-map.png').convert('RGB')
        self.assertEqual(huts.find(image.load(),MAP_X,MAP_Y,TILE,COLS,ROWS),{(8,6),(11,9)})

    def scene(self,variant,kind='Militia',city=False,blocked=()):
        sprite=Image.open(Path(__file__).parent/'tests/fixtures/tribal-hut-game-sprite.png').convert('RGB')
        image=Image.new('RGB',(320,200),(0,0,0));image.paste(sprite,(MAP_X+4*TILE,MAP_Y+5*TILE))
        grid=[['W']*COLS for _ in range(ROWS)]
        for x in range(3,9):grid[5][x]='L'
        grid[5][9]='.'
        unit=dict(id=7,type=kind,x=5,y=5)
        towns=[dict(id=1,x=5,y=5)] if city else []
        state=SimpleNamespace(units=lambda *args:[unit],cities=lambda *args:towns,
                              gold=lambda me:0,techs=lambda me:[])
        frame=SimpleNamespace(px=image.load(),img=image,terrain_grid=lambda:grid)
        bot=Bot.__new__(Bot);bot.experiment_variant=variant;bot.last_map_pos=(5,5)
        bot.moving_unit_id=7;bot.scout_ids=set();bot.turns_seen={1};bot.recorder=None
        bot.snap=lambda **kw:state;bot.my_civ=lambda s:1;bot.review_exploration=lambda *a:None
        bot.route_blocks=lambda *a:set(blocked)
        return bot,frame,state

    def test_actual_game_sprite_is_detected(self):
        _,frame,_=self.scene('control')
        self.assertEqual(huts.find(frame.px,MAP_X,MAP_Y,TILE,COLS,ROWS),{(4,5)})

    def test_same_screen_control_explores_east_treatment_enters_hut_west(self):
        for variant,direction in [('control',(1,0)),(huts.AGGRESSIVE_VARIANT,(-1,0))]:
            bot,frame,state=self.scene(variant)
            keys=bot.explore_keys((5,5),frame)
            self.assertEqual(keys[0],DIRS[direction])
            if variant==huts.AGGRESSIVE_VARIANT:
                self.assertEqual(bot.exploration_map.last_choice[7]['target'],(4,5))
                self.assertTrue(bot.village_tracker.orders[7]['visible'])
                self.assertFalse(any(e['kind']=='tribal_hut_visit' for e in bot.village_tracker.events))

    def test_civilians_siege_boats_and_only_city_guard_do_not_get_hut_priority(self):
        for kind,city in [('Settlers',False),('Diplomat',False),('Catapult',False),('Trireme',False),('Militia',True)]:
            bot,frame,_=self.scene(huts.AGGRESSIVE_VARIANT,kind,city)
            bot.explore_keys((5,5),frame)
            self.assertFalse(bot.exploration_map.last_choice[7].get('village_priority',False))

    def test_real_occupied_or_blocked_hut_is_not_blindly_attacked(self):
        bot,frame,_=self.scene(huts.AGGRESSIVE_VARIANT,blocked={(4,5)})
        self.assertEqual(bot.explore_keys((5,5),frame)[0],DIRS[(1,0)])

    def test_farther_known_hut_is_prioritized_without_six_step_cutoff(self):
        m=exploration.Map(40,10)
        m.known={(x,y):'W' for x in range(40) for y in range(10)}
        for x in range(1,20):m.known[x,5]='L'
        del m.known[20,5]
        choice=m.choose((10,5),1,villages={(1,5)},prefer_villages=True,village_cost_limit=None)
        self.assertEqual(choice['target'],(1,5))

    def test_spare_guard_can_explore_but_settler_does_not_count_as_guard(self):
        u=dict(id=1,type='Militia',x=2,y=2);city=dict(x=2,y=2)
        self.assertFalse(huts.military_explorer(u,[u,dict(u,id=2,type='Settlers')],[city]))
        self.assertTrue(huts.military_explorer(u,[u,dict(u,id=2,type='Phalanx')],[city]))


if __name__=='__main__':unittest.main()
