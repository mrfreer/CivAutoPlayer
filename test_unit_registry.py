import unittest
import json
from types import SimpleNamespace
from unittest.mock import Mock,patch
from PIL import Image
from unit_registry import UnitRegistry
from civbot import Bot,UnitInfo
import campaign
import test_campaign
from pathlib import Path


class RegistryTests(unittest.TestCase):
    def test_saved_fractional_settler_is_not_rejected_as_point_two_decimal(self):
        data=json.loads((Path(__file__).parent/'tests/fixtures/unit_identity_submoves.json').read_text(encoding='utf-8-sig'))
        roster=UnitRegistry();roster.refresh(data['units'])
        panel=UnitInfo(data['panel'])
        self.assertEqual(panel.moves,'0.2')
        self.assertEqual([u['id'] for u in roster.candidates(1,'Settlers',panel,data['cities'])],[9])

    def unit(self,uid=1,**kw):
        return dict(dict(id=uid,civ=1,type='Settlers',x=20,y=20,moves=1,
                         home=7,busy=False,fortified=False,sentry=False),**kw)

    def test_fresh_roster_indexes_stacks_removes_dead_and_keeps_civs_distinct(self):
        r=UnitRegistry();r.refresh([self.unit(),self.unit(2),self.unit(civ=2)])
        self.assertEqual(len(r.tiles[20,20]),3)
        r.refresh([self.unit(2,x=21)])
        self.assertEqual(set(r.units),{(1,2)})
        self.assertNotIn((20,20),r.tiles)

    def test_panel_moves_and_home_disambiguate_without_guessing_unreadable_home(self):
        r=UnitRegistry();r.refresh([self.unit(),self.unit(2,moves=1/3),self.unit(3,home=8)])
        cities=[dict(id=7,name='Rome'),dict(id=8,name='Paris')]
        panel=UnitInfo(['Romans','Settlers','Moves: 1/3','Rome'])
        self.assertEqual([u['id'] for u in r.candidates(1,'Settlers',panel,cities)],[2])
        panel=UnitInfo(['Romans','Settlers','Moves: 1','P?ris'])
        self.assertEqual({u['id'] for u in r.candidates(1,'Settlers',panel,cities)},{1,3})

    def scene(self):
        return Image.frombytes('RGB',(320,200),bytes((i*31+i//53)%256 for i in range(320*200*3)))

    def test_viewport_survives_one_blink_but_rejects_pan_and_empty_sea(self):
        r=UnitRegistry();img=self.scene();r.remember((10,12),img)
        blink=img.copy();blink.paste((0,0,0),(80,8,96,24))
        self.assertEqual(r.aligned_offset(blink),(10,12))
        pan=Image.new('RGB',img.size);pan.paste(img,(-16,0))
        self.assertIsNone(r.aligned_offset(pan))
        sea=Image.new('RGB',img.size,'blue');r.remember((10,12),sea)
        self.assertIsNone(r.aligned_offset(sea))

    def test_cached_verified_view_resolves_same_type_units_when_city_is_obscured(self):
        b=Bot.__new__(Bot);b.identity_map_image=self.scene()
        units=[self.unit(),self.unit(2,x=25)]
        s=SimpleNamespace(units=lambda *a:units,cities=lambda *a:[dict(x=20,y=20)])
        self.assertEqual(b.active_map_pos(s,1,'Settlers',(1,1),{(1,1)})['id'],1)
        self.assertEqual(b.active_map_pos(s,1,'Settlers',(6,1),set())['id'],2)

    def test_stack_probe_moves_anonymous_settler_without_job_or_founding_and_is_bounded(self):
        b=Bot.__new__(Bot);b.unresolved_stack=[self.unit(),self.unit(2)]
        b.state=object();b.turns_seen={1};b.recorder=Mock();b.act=Mock()
        s=SimpleNamespace(cities=lambda *a:[],units=lambda *a:b.unresolved_stack,explored=lambda *a:True)
        world=SimpleNamespace(is_land=lambda *a:True)
        info=UnitInfo(['Romans','Settlers','Moves: 1','Rome'])
        with patch('civbot.terrain.read_map',return_value=world):
            self.assertTrue(b.separate_unidentified_stack(info,s,1,(1,1),set()))
            self.assertFalse(b.separate_unidentified_stack(info,s,1,(1,1),set()))
        self.assertEqual(set(b.active_stack_candidates),{1,2})
        self.assertTrue(b.act.call_args.args[1][0].startswith('kp'))

    def test_saved_1991_failure_can_reuse_verified_view_with_two_live_settlers(self):
        b=Bot.__new__(Bot);b.unit_registry=UnitRegistry()
        with Image.open(Path(__file__).parent/'tests/fixtures/unit_identity_1991.png') as img:
            b.identity_map_image=img.copy()
        b.unit_registry.remember((59,32),b.identity_map_image)
        units=[self.unit(4,x=72,y=36,home=17),self.unit(6,x=71,y=37,home=17)]
        cities=[dict(id=0,name='Rome',x=71,y=36),dict(id=17,name='Carthage',x=66,y=38)]
        s=SimpleNamespace(units=lambda *a:units,cities=lambda *a:cities)
        b.identity_panel=UnitInfo(['Romans','Settlers','Moves: 1','Carthage','(Plains)'])
        self.assertEqual(b.active_map_pos(s,1,'Settlers',(12,5),set())['id'],6)


class CommitmentTests(unittest.TestCase):
    # Exercise the changed margins against the existing real campaign planner.
    def test_aggressive_launches_at_lower_margin_and_does_not_immediately_retreat(self):
        fixture=test_campaign.CampaignTests();fixture.setUp()
        p=fixture.p
        fixture.enemy[0]['defence']=7  # screening 14 vs two Catapults' 12
        def update(turn):
            p.update(fixture.cities,fixture.units,fixture.enemy,war,fixture.world,fixture.known,{1:2},turn)
        war=dict(me=1,hostile={2},launch_margin=.8,retreat_margin=.5)
        update(0);self.assertEqual(p.phase,'march')
        fixture.enemy[0]['defence']=10
        update(1);self.assertEqual(p.phase,'march')
        fixture.enemy[0]['defence']=20
        update(2);self.assertEqual(p.phase,'retreat')
