import unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
import campaign
from civbot import Bot,UnitInfo
import test_campaign


class DeploymentTests(unittest.TestCase):
    def fixture(self):
        f=test_campaign.CampaignTests();f.setUp();return f

    def update(self,f):
        f.p.update(f.cities,f.units,f.enemy,dict(me=1,hostile={2},mobilize_siege=True,
                    minimum_attackers=1,launch_margin=.8,retreat_margin=.5),
                   f.world,f.known,{1:2},0)

    def test_one_catapult_wakes_and_leaves_before_second_catapult_or_escort_exists(self):
        f=self.fixture();f.units=f.units[:2]+[dict(f.units[3],fortified=True)]
        self.update(f)
        self.assertEqual(f.p.phase,'assembly')
        self.assertEqual(f.p.activation_ids(),{3})
        self.assertNotEqual(f.p.assembly_square(),campaign.location(f.home))
        self.assertIsInstance(f.p.order(f.units[-1]),tuple)

    def test_single_catapult_and_escort_launch_from_forward_rally(self):
        f=self.fixture();f.units=f.units[:4];self.update(f)
        rally=f.p.assembly_square()
        for u in f.units:
            if u['id'] in f.p.members:u.update(x=rally[0],y=rally[1])
        self.update(f)
        self.assertEqual(f.p.phase,'march')
        self.assertEqual(sum(r['role']=='attacker' for r in f.p.members.values()),1)
        self.assertEqual(f.p.retained_defenders(f.home),2)

    def test_forward_rally_replans_when_field_escort_cannot_reach_it(self):
        f = self.fixture()
        f.units = f.units[:4]
        f.known = {(x, 10): 'L' for x in range(10, 15)}
        self.update(f)
        self.assertEqual(f.p.rally, (12, 10))
        escort = next(u for u in f.units if f.p.members.get(u['id'], {}).get('role') == 'escort')
        escort['x'] = 13
        rejected = {((13, 10), (12, 10))}
        self.assertEqual(f.p.order(escort, rejected), 'wait')
        self.assertEqual(f.p.rally, (13, 10))
        self.assertEqual(f.p.order(f.units[3]), (1, 0))
        for unit in f.units:
            if unit['id'] in f.p.members:
                unit['x'] = 13
        self.update(f)
        self.assertEqual(f.p.phase, 'march')
        self.assertEqual(f.p.retained_defenders(f.home), 2)

    def test_arrival_targets_require_road_setup_and_viable_lead(self):
        for road, leader, expected in (
            (False, True, 'no_safe_arrival_window'),
            (True, False, 'no_viable_arrival_leader'),
            (True, True, None),
        ):
            with self.subTest(road=road, leader=leader):
                f = self.fixture()
                f.world.has = lambda *args: road
                if leader:
                    f.units.append(f.unit(6, 'Knights', 4))
                f.p.update(f.cities, f.units, f.enemy,
                           dict(me=1, hostile={2}, attack_on_arrival=True, launch_margin=.8),
                           f.world, f.known, {1: 2}, 1)
                if expected:
                    self.assertEqual(f.p.phase, 'idle')
                    self.assertIn(expected, f.p.events[-1]['reasons'])
                else:
                    self.assertEqual(f.p.phase, 'march')
                    self.assertEqual(f.p.members[6]['role'], 'attacker')

    def bot(self,guards=1):
        b=Bot.__new__(Bot);u=dict(id=3,civ=1,type='Catapult',x=10,y=10)
        c=dict(id=1,owner=1,x=10,y=10,name='Rome')
        s=SimpleNamespace(cities=lambda *a:[c])
        b.turns_seen={1};b.snap=Mock(return_value=s);b.my_civ=Mock(return_value=1)
        b.active_map_pos=Mock(return_value=u);b.refresh_campaign=Mock(return_value=None)
        b.scout_ids=set();b.reinforce={};b.threats=Mock(return_value=[])
        b.city_defenders=Mock(return_value=[dict(id=10+i,type='Phalanx') for i in range(guards)])
        b.city_need=Mock(return_value=3);b.counterattack_step=Mock(return_value=None)
        b.deploy_siege=Mock(return_value=(1,0))
        return b

    def test_new_catapult_moves_with_a_home_guard_without_waiting_for_three_defenders(self):
        b=self.bot();info=UnitInfo(['Romans','Catapult','Moves: 1','Rome'])
        self.assertEqual(b.military_plan(info,(1,1),{(1,1)},None),['kp6'])
        b.deploy_siege.assert_called_once()

    def test_empty_home_still_retains_the_last_defense(self):
        b=self.bot(0);info=UnitInfo(['Romans','Catapult','Moves: 1','Rome'])
        self.assertEqual(b.military_plan(info,(1,1),{(1,1)},None),['space'])
        b.deploy_siege.assert_not_called()

    def test_without_enemy_city_new_siege_explores_outward_instead_of_returning_home(self):
        b=Bot.__new__(Bot);b.state=object();b.turns_seen={1};b.route_blocks=Mock(return_value=set())
        s=SimpleNamespace(explored=lambda me,x,y:9<=x<=11 and 9<=y<=11,
                          cities=lambda:[],diplomacy=lambda *a:dict(peace=True,war=False))
        world=SimpleNamespace(is_land=lambda *a:True)
        with patch('civbot.terrain.read_map',return_value=world):
            step=b.deploy_siege(s,1,dict(id=3,x=10,y=10,type='Catapult'))
        self.assertIsInstance(step,tuple)
        self.assertNotEqual(step,(0,0))

    def test_unrevealed_map_does_not_generate_a_blind_siege_route(self):
        b=Bot.__new__(Bot);b.state=object();b.turns_seen={1};b.route_blocks=Mock(return_value=set())
        s=SimpleNamespace(explored=lambda *a:False,cities=lambda:[],diplomacy=lambda *a:dict(peace=True))
        with patch('civbot.terrain.read_map',return_value=SimpleNamespace(is_land=lambda *a:True)):
            self.assertIsNone(b.deploy_siege(s,1,dict(id=3,x=10,y=10,type='Catapult')))
