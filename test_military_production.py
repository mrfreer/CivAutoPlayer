import unittest
from types import SimpleNamespace
import campaign
import military_production as military
import production
import terrain
from test_counterattack import CounterattackTests


class SustainedArmyTests(unittest.TestCase):
    def setUp(self):
        self.cities=[dict(id=0,owner=1,name='Rome',x=10,y=10,size=5),
                     dict(id=1,owner=1,name='Veii',x=12,y=10,size=3)]
        self.units=[self.unit(i,'Phalanx',10,10,0) for i in (0,1)]+[
            self.unit(2,'Phalanx',12,10,1)]

    def unit(self,i,kind,x=10,y=10,home=0):
        return dict(id=i,civ=1,type=kind,x=x,y=y,home=home,
                    attack=6 if kind=='Catapult' else 1,defence=2,moves=1)

    def plan(self,**changes):
        args=dict(cities=self.cities,units=self.units,queued={},needs={0:2,1:1},
                  capacities={0:8,1:5})
        args.update(changes);return military.plan(**args)

    def test_builds_before_any_target_and_selects_one_producer(self):
        r=self.plan();self.assertEqual((r['role'],r['producer']),('attacker',0))
        self.assertEqual(r['escorts'],0)

    def test_live_and_queued_attackers_stop_at_target_then_request_escorts(self):
        self.units += [self.unit(i,'Catapult') for i in (3,4,5)]
        r=self.plan(queued={1:'Catapult'})
        self.assertEqual((r['role'],r['queued_attackers']),('escort',1))
        self.units += [self.unit(i,'Phalanx',11,10) for i in (7,8)]
        self.assertIsNone(self.plan(queued={1:'Catapult'})['role'])
        self.units=[u for u in self.units if u['id']!=4]
        self.assertEqual(self.plan(queued={1:'Catapult'})['role'],'attacker')

    def test_keeps_home_guards_and_does_not_count_a_replacement_as_spare_escort(self):
        r=self.plan(queued={0:'Phalanx',1:'Phalanx'})
        self.assertEqual(r['queued_escorts'],2)
        self.units=[u for u in self.units if u['id']!=0]
        self.assertEqual(self.plan(queued={0:'Phalanx',1:'Phalanx'})['queued_escorts'],1)

    def test_unsafe_or_full_producer_is_replaced_or_budget_is_blocked(self):
        self.assertEqual(self.plan(threatened={0})['producer'],1)
        self.assertEqual(self.plan(capacities={0:2,1:5})['producer'],1)
        self.assertIsNone(self.plan(threatened={0,1})['producer'])
        self.cities[0]['disorder']=True;self.cities[1]['size']=1
        self.assertIsNone(self.plan()['producer'])

    def test_scouts_and_stale_cached_units_do_not_fill_army_quota(self):
        self.units.append(self.unit(3,'Catapult'))
        self.assertEqual(self.plan(excluded={3})['attackers'],0)
        self.units[-1].update(identity_source='cached_city_type',identity_age_turns=9)
        self.assertEqual(self.plan()['attackers'],0)

    def test_rule_does_not_override_founders_or_defense_and_stops_when_role_cleared(self):
        c=CounterattackTests().context(threatened=False,n_cities=4,size=4,modern=3,
            supported=3,cap=6,free_sites=0,sustained_army=True,army_production_role='attacker')
        names=['Settlers','Catapult','Phalanx','Library','Temple'];trace={}
        self.assertEqual(production.choose_by_rules(names,c,trace),'Catapult')
        self.assertEqual(trace['winning_rule'],'sustained_army_attacker')
        self.assertEqual(production.choose_by_rules(names,{**c,'disorder':True}),'Temple')
        self.assertEqual(production.choose_by_rules(names,{**c,'defenders':0}),'Phalanx')
        self.assertEqual(production.choose_by_rules(names,{**c,'n_cities':1,'size':2,'free_sites':3}),'Settlers')

    def test_campaign_requires_four_attackers_two_escorts_and_leaves_two_guards(self):
        home=self.cities[0];enemy_city=dict(id=3,owner=2,x=14,y=10,size=3)
        units=[self.unit(i,'Phalanx') for i in range(4)]+[self.unit(i,'Catapult') for i in range(4,8)]
        enemy=[dict(self.unit(9,'Militia',14,10),civ=2)]
        known={(x,y):'L' for x in range(9,16) for y in range(9,12)}
        world=SimpleNamespace(is_land=lambda *a:True,terrain=lambda *a:terrain.PLAINS)
        war=dict(me=1,hostile={2},minimum_attackers=4,minimum_escorts=2)
        p=campaign.Campaign();p.update([home,enemy_city],units,enemy,war,world,known,{0:2},0)
        self.assertEqual(p.phase,'march')
        self.assertEqual(sum(r['role']=='attacker' for r in p.members.values()),4)
        self.assertEqual(sum(r['role']=='escort' for r in p.members.values()),2)
        self.assertEqual(p.retained_defenders(home),2)
        p=campaign.Campaign();p.update([home,enemy_city],units[:-1],enemy,war,world,known,{0:2},0)
        self.assertEqual(p.phase,'assembly')
        self.assertEqual(p.demand(home,{}),'attacker')


if __name__=='__main__':unittest.main()
