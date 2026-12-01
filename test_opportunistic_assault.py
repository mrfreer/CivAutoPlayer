import unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
import campaign
import terrain
from civbot import Bot,UnitInfo
import test_campaign


class AssaultTests(unittest.TestCase):
    def setup_attack(self):
        b=Bot.__new__(Bot);b.state=object();b.bot_profile='army-aggressive';b.turns_seen={1}
        city=dict(id=2,owner=2,x=14,y=10)
        enemy=dict(id=9,civ=2,type='Phalanx',defence=2,x=14,y=10)
        unit=dict(id=3,civ=1,type='Catapult',attack=6,x=13,y=10,moves=1)
        s=SimpleNamespace(cities=lambda:[city],units=lambda:[enemy],explored=lambda *a:True,
                          diplomacy=lambda *a:dict(peace=False,war=True))
        world=SimpleNamespace(terrain=lambda *a:terrain.PLAINS)
        return b,s,unit,enemy,world

    def test_lone_catapult_takes_favorable_adjacent_city_without_assembly(self):
        b,s,u,e,w=self.setup_attack()
        with patch('civbot.terrain.read_map',return_value=w):
            self.assertEqual(b.siege_city_attack(s,1,u),(1,0))
        self.assertEqual(b.city_assault['target'],(14,10))

    def test_no_peace_breaking_blind_empty_or_bad_odds_assault(self):
        for change in ('peace','unknown','empty','strong','tired'):
            b,s,u,e,w=self.setup_attack()
            if change=='peace':s.diplomacy=lambda *a:dict(peace=True,war=False)
            if change=='unknown':s.explored=lambda *a:False
            if change=='empty':s.units=lambda:[]
            if change=='strong':e['defence']=10
            if change=='tired':u['moves']=1/3
            with self.subTest(change=change),patch('civbot.terrain.read_map',return_value=w):
                self.assertIsNone(b.siege_city_attack(s,1,u))

    def test_actual_opportunistic_input_is_recorded_as_city_attack_not_capture(self):
        b=Bot.__new__(Bot);info=UnitInfo(['Romans','Catapult','Moves: 1','Rome'])
        frame=Mock();frame.is_map_view.return_value=True;frame.has_popup.return_value=False
        frame.panel_lines.return_value=info.lines
        b.grab=Mock(return_value=frame);b.press=Mock();b.moving_unit_id=3;b.turns_seen={1}
        b.city_assault=dict(unit_id=3,target=(14,10));b.recorder=Mock()
        b.movement_state=Mock(side_effect=[(13,10,1,1,'Catapult'),(14,10,0,1,'Catapult')])
        with patch('civbot.time.sleep'):self.assertTrue(b.act(info,['kp6']))
        event=b.recorder.event.call_args
        self.assertEqual(event.args[0],'campaign_attack_order')
        self.assertEqual(event.kwargs['mode'],'opportunistic')
        self.assertEqual(event.kwargs['verification'],'input_sent_not_combat_confirmed')

    def test_campaign_catapult_strikes_adjacent_knight_instead_of_ignoring_it(self):
        f=test_campaign.CampaignTests();f.setUp()
        f.enemy.append(dict(id=20,civ=2,type='Knights',x=11,y=10,attack=4,defence=2))
        f.update()
        self.assertEqual(f.p.order(f.units[3]),(1,0))
        self.assertEqual(f.p.events[-1]['kind'],'campaign_interception_selected')

    def test_temporary_missing_reading_does_not_delete_or_invent_a_unit(self):
        f=test_campaign.CampaignTests();f.setUp();f.update()
        cat=f.units.pop(3)
        f.update(1)
        self.assertTrue(f.p.uncertain);self.assertIn(3,f.p.members)
        self.assertEqual(f.p.order(f.units[-1]),'wait')
        f.units.append(cat);f.update(1)
        self.assertFalse(f.p.uncertain);self.assertNotIn(3,f.p.losses)
        f.units.remove(cat);f.update(2);f.update(3)
        self.assertNotIn(3,f.p.members);self.assertIn(3,f.p.losses)

    def test_rally_does_not_wait_on_the_recorded_knight_attack_square(self):
        f=test_campaign.CampaignTests();f.setUp()
        f.enemy.append(dict(id=20,civ=2,type='Knights',x=12,y=11,attack=4,defence=2))
        f.p.update(f.cities,f.units,f.enemy,dict(me=1,hostile={2},mobilize_siege=True),
                   f.world,f.known,{1:2},0)
        self.assertGreater(terrain.dist(f.p.assembly_square(),(12,11)),1)
