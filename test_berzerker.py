import unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
import berzerker,bot_profiles,production,worker_agent,surprise_attack
from civbot import Bot,UnitInfo,DIRS
import test_surprise_attack as surprise_fixtures


class BerzerkerTests(unittest.TestCase):
    def state(self):
        self.unit=dict(id=1,civ=1,type='Militia',x=10,y=10,attack=1,moves=1,home=0)
        self.enemy=dict(id=2,civ=2,type='Armor',x=11,y=10,attack=10,moves=3)
        self.city=dict(id=0,owner=1,x=10,y=10,name='Rome',size=1)
        return SimpleNamespace(units=lambda me=None:[self.unit] if me==1 else [self.unit,self.enemy],
            cities=lambda me=None:[self.city],explored=lambda *a:True,
            diplomacy=lambda *a:dict(peace=True))

    def test_explicit_profile_not_added_to_mixed_pool(self):
        self.assertEqual(bot_profiles.NAMES['berzerker'],'BERZERKER')
        self.assertEqual(worker_agent.plan('berzerker',2),['berzerker']*2)
        self.assertNotIn('berzerker',worker_agent.plan('mixed',12))

    def test_attacker_production_ignores_guard_growth_support_and_threat_gates(self):
        trace={}
        c=dict(bot_profile='berzerker',defenders=0,modern=0,size=1,n_cities=1,
               supported=9,cap=2,disorder=True,threatened=True,reserve_capital_growth=True)
        self.assertEqual(production.choose_by_rules(['Temple','Settlers','Phalanx','Catapult'],c,trace),'Catapult')
        self.assertEqual(trace['winning_rule'],'berzerker_all_out_attack')
        self.assertEqual(production.choose_by_rules(['City Walls','Militia'],c),'Militia')

    def test_lone_militia_attacks_stronger_peaceful_enemy(self):
        s=self.state();world=SimpleNamespace(is_land=lambda *a:True)
        self.assertEqual(berzerker.attack_step(s,1,self.unit,world),((1,0),(11,10)))
        self.assertIn(2,bot_profiles.campaign_hostile('berzerker',1,s.diplomacy))

    def test_hidden_or_unreachable_targets_do_not_invent_an_attack(self):
        s=self.state();world=SimpleNamespace(is_land=lambda *a:True)
        s.explored=lambda me,x,y:(x,y)==(10,10)
        self.assertIsNone(berzerker.attack_step(s,1,self.unit,world))
        s.explored=lambda *a:True;world.is_land=lambda x,y:(x,y)==(10,10)
        self.assertIsNone(berzerker.attack_step(s,1,self.unit,world))

    def test_military_dispatch_bypasses_security_campaign_and_home_guard(self):
        s=self.state();b=Bot.__new__(Bot);b.bot_profile='berzerker';b.turns_seen={1};b.state=object()
        b.snap=Mock(return_value=s);b.my_civ=Mock(return_value=1)
        b.active_map_pos=Mock(return_value=self.unit);b.recorder=Mock()
        b.security_order=Mock(side_effect=AssertionError('must not defend'))
        b.refresh_campaign=Mock(side_effect=AssertionError('must not assemble'))
        b.campaign_protected={1}
        with patch('civbot.terrain.read_map',return_value=SimpleNamespace(is_land=lambda *a:True)):
            result=b.military_plan(UnitInfo(['Roman','Militia','Moves: 1','Rome']),(7,6),{(7,6)},None)
        self.assertEqual(result,[DIRS[(1,0)]])
        self.assertEqual(b.city_need(s,1,self.city,[self.enemy]),0)

    def test_militia_can_break_treaty_only_for_fresh_verified_order(self):
        f=surprise_fixtures.SurpriseAttackTests();b,s=f.make_bot();b.bot_profile='berzerker';b.surprise_policy=None
        f.unit.update(type='Militia',attack=1)
        b.surprise_order=surprise_attack.order_context(s,1,7,(10,10),(11,10),1,{2},min_attack=1)
        with patch('surprise_attack.treaty_menu',return_value=('Treaty',[])):
            self.assertTrue(b.handle_surprise_treaty(object()))
            self.assertFalse(b.handle_surprise_treaty(object()))
        b.select_item.assert_called_once()


if __name__=='__main__':unittest.main()
