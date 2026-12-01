import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
import counterattack
import production
import terrain
from civbot import Bot


class CounterattackTests(unittest.TestCase):
    def setUp(self):
        self.city = dict(id=1, name='Rome', owner=1, x=10, y=10, size=3)
        self.unit = dict(id=7, civ=1, home=1, type='Catapult', attack=6, defence=1,
                         x=10, y=10, moves=1, fortified=False)
        self.enemy = dict(id=7, civ=2, type='Militia', attack=1, defence=1,
                          x=11, y=10, moves=1, fortified=False)
        self.world = SimpleNamespace(is_land=lambda *a: True, terrain=lambda *a: terrain.PLAINS)

    def context(self, **kw):
        return dict(dict(defenders=3, modern=3, n_cities=2, settlers=0, size=3,
            capital=True, disorder=False, coastal=False, threatened=True,
            supported=3, cap=5, garrison_target=3, dedicated_defenders=3,
            counterattackers=0, free_sites=0), **kw)

    def test_production_prefers_one_catapult_after_garrison(self):
        names=['Phalanx', 'Catapult', 'Chariot', 'Library']
        self.assertEqual(production.choose_by_rules(names,self.context()),'Catapult')
        for changes in [dict(counterattackers=1), dict(supported=5),
                        dict(dedicated_defenders=1), dict(disorder=True)]:
            c=self.context();c.update(changes)
            self.assertNotEqual(production.choose_by_rules(names,c),'Catapult')

    def test_targets_only_local_favorable_field_combat(self):
        pick=lambda e,cs=None: counterattack.targets(self.unit,[self.city],[e],cs or [self.city],self.world)
        self.assertEqual(pick(self.enemy),[(11,10)])
        self.assertEqual(pick({**self.enemy,'x':14}),[])
        self.assertEqual(pick({**self.enemy,'defence':10}),[])
        self.assertEqual(pick({**self.enemy,'type':'Battleship'}),[])
        self.assertEqual(pick(self.enemy,[self.city,dict(x=11,y=10)]),[])
        self.assertEqual(pick({**self.enemy,'defence':3,'fortified':True}),[])

    def test_foreign_unit_with_same_id_does_not_supply_movement_state(self):
        b=Bot.__new__(Bot)
        b.snap=lambda **kw: SimpleNamespace(units=lambda me: [self.unit] if me==1 else [self.enemy])
        b.my_civ=lambda s:1
        self.assertEqual(b.movement_state(7)[:2],(10,10))

    def test_peaceful_units_are_not_counterattack_targets(self):
        b=Bot.__new__(Bot)
        b.state=object();b.turns_seen={1};b.blocked={}
        s=SimpleNamespace(units=lambda me=None: [self.unit] if me==1 else [self.unit,self.enemy],
            cities=lambda me=None:[self.city],diplomacy=lambda *a:dict(peace=True))
        with patch('civbot.terrain.read_map',return_value=self.world):
            self.assertIsNone(b.counterattack_step(s,1,self.unit))

    def test_siege_keeps_one_home_defender_and_does_not_wait_for_three(self):
        b=Bot.__new__(Bot)
        s=SimpleNamespace(cities=lambda *a:[self.city])
        b.snap=lambda **kw:s;b.my_civ=lambda s:1
        b.active_map_pos=lambda *a:self.unit;b.turns_seen={1}
        b.scout_ids={7};b.reinforce={};b.threats=lambda *a:[(self.city,[self.enemy],[])]
        b.city_defenders=lambda *a:[self.unit]
        b.city_need=lambda *a:3
        b.counterattack_step=Mock(return_value=(1,0))
        info=SimpleNamespace(type='Catapult',lines=['Romans','Catapult','Moves: 1','Rome'])
        self.assertEqual(b.military_plan(info,(1,1),{(1,1)},None),['space'])
        b.counterattack_step.assert_not_called()
        b.city_defenders=lambda *a:[self.unit,dict(id=2,type='Phalanx')]
        self.assertEqual(b.military_plan(info,(1,1),{(1,1)},None),['kp6'])
        b.city_defenders=lambda *a:[self.unit]+[dict(id=i,type='Phalanx') for i in [1,2,3]]
        self.assertEqual(b.military_plan(info,(1,1),{(1,1)},None),['kp6'])
        b.counterattack_step.return_value=None
        self.assertEqual(b.military_plan(info,(1,1),{(1,1)},None),['space'])

    def test_reserved_modern_home_guard_cannot_be_sent_scouting_or_reinforcing(self):
        b=Bot.__new__(Bot);unit=dict(self.unit,type='Phalanx')
        b.snap=lambda **kw:SimpleNamespace(cities=lambda *a:[self.city]);b.my_civ=lambda s:1
        b.active_map_pos=lambda *a:unit;b.turns_seen={1}
        b.refresh_campaign=Mock(return_value=None);b.campaign_protected={7}
        b.scout_ids={7};b.reinforce={7:'Other city'}
        info=SimpleNamespace(type='Phalanx',lines=['Romans','Phalanx','Moves: 1','Rome'])
        self.assertEqual(b.military_plan(info,(1,1),{(1,1)},None),['f'])
        self.assertFalse(b.scout_ids);self.assertFalse(b.reinforce)


if __name__=='__main__':
    unittest.main()
