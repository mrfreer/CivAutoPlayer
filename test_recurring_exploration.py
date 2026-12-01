import unittest,json,struct
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
import exploration,exploration_director as ed,naval_exploration as sea,production,strategy
from civbot import Bot


class RecurringExplorationTests(unittest.TestCase):
    def test_explicit_scout_policy_is_independent_of_other_rule_variants(self):
        b=Bot.__new__(Bot)
        for variant in ('control','safe_second_city','early_city_roads','research_budget_recovery'):
            b.experiment_variant=variant;b.early_first_scout=True
            self.assertTrue(b.first_scout_enabled())
        b.experiment_variant='early_first_scout';b.early_first_scout=False
        self.assertFalse(b.first_scout_enabled())

    def test_memory_visibility_replaces_phantom_visual_terrain(self):
        s=SimpleNamespace(field=lambda name:b'visibility',cities=lambda *args:[],
                          units=lambda *args:[],explored=lambda me,x,y:(x,y)==(2,3))
        world=SimpleNamespace(is_land=lambda x,y:True)
        bot=SimpleNamespace(state=object(),turns_seen=[1],route_blocks=lambda *args:set(),
                            exploration_event=Mock(),exploration_map=exploration.Map())
        bot.exploration_map.known={(2,3):'W',(7,7):'L'}
        with patch.object(ed.terrain,'read_map',return_value=world):
            ed.ExplorationMixin.review_exploration(bot,s,1)
        self.assertEqual(bot.exploration_map.known,{(2,3):'L'})
        newer=SimpleNamespace(is_land=lambda x,y:True)
        bot.exploration_director.review(s,1,newer,1,set())
        self.assertIs(bot.exploration_director.world,newer)

    def test_missing_scout_or_temporary_block_is_not_exhaustion(self):
        known={(x,y):'W' for x in range(8) for y in range(8)}
        for x in (2,3,4):known[x,3]='L'
        del known[5,3]
        r=exploration.frontier_review(known,[(2,3)],blocked={(3,3)},width=8,height=8)
        self.assertEqual(r['state'],'blocked');self.assertTrue(r['frontiers'])
        self.assertEqual(exploration.frontier_review(known,[(2,3)],width=8,height=8)['state'],'pending')
        known[5,3]='W'
        self.assertEqual(exploration.frontier_review(known,[(2,3)],width=8,height=8)['state'],'complete')

    def test_completed_land_reopens_after_new_shore_landing(self):
        known={(x,y):'W' for x in range(12) for y in range(8)}
        known[2,3]='L';known[9,3]='L';del known[10,3]
        self.assertEqual(exploration.frontier_review(known,[(2,3)],width=12,height=8)['state'],'complete')
        self.assertEqual(exploration.frontier_review(known,[(2,3),(9,3)],width=12,height=8)['state'],'pending')

    def test_no_map_knowledge_cannot_prove_completion(self):
        self.assertEqual(exploration.frontier_review({},[(2,3)])['state'],'unknown')

    def ocean_gap(self):
        known={(x,y):'W' for x in range(80) for y in range(50)}
        known[2,10]='L';known[10,10]='L';del known[11,10]
        return known

    def test_early_ship_stays_coastal_later_ships_cross_ocean(self):
        known=self.ocean_gap()
        self.assertIsNone(sea.sea_order((3,10),'Trireme',known))
        for kind in ('Sail','Frigate','Transport'):
            result=sea.sea_order((3,10),kind,known)
            self.assertIsNotNone(result)
            target=((3+result['direction'][0])%80,10+result['direction'][1])
            self.assertEqual(known[target],'W')

    def test_ships_do_not_route_over_hidden_water_enemy_tiles_or_rejected_edges(self):
        known={(2,10):'L',(3,10):'W',(4,10):'W'}
        self.assertIsNone(sea.sea_order((3,10),'Sail',known,blocked={(4,10)}))
        self.assertIsNone(sea.sea_order((3,10),'Sail',known,edges={((3,10),(4,10))}))

    def test_game_unit_table_confirms_capacity_and_speed(self):
        data=json.loads((Path(__file__).parent/'tests/fixtures/naval_unit_profile.json').read_text())
        for kind,raw in data['records'].items():
            record=bytes.fromhex(raw)
            self.assertEqual(sea.SHIPS[kind]['capacity'],struct.unpack_from('<h',record,28)[0])
            self.assertEqual(sea.SHIPS[kind]['moves'],struct.unpack_from('<h',record,16)[0])

    def context(self,**kw):
        c=dict(defenders=2,modern=2,n_cities=3,settlers=0,size=3,capital=False,disorder=False,
               coastal=True,threatened=False,supported=2,cap=4,role='builder',city_target=3,
               free_sites=0,garrison_target=2,need_explorer=True,spare_military=False,
               dedicated_defenders=2,counterattackers=1,bot_profile='science',builder_priority=True,
               exploration_audited=True,need_ship=False,explorer_production_committed=False)
        c.update(kw);return c

    def test_frontier_staffing_precedes_optional_science_buildings(self):
        self.assertEqual(production.choose_by_rules(['Militia','Phalanx','Library'],self.context()),'Militia')
        self.assertEqual(production.choose_by_rules(['Sail','Militia','Library'],self.context(need_ship=True,need_explorer=False,exploration_ship='Sail')),'Sail')
        self.assertEqual(production.choose_by_rules(['Militia','Phalanx','Library'],self.context(threatened=True,defenders=1)),'Phalanx')

    def test_exhausted_land_prioritizes_boat_research_only_when_requested(self):
        names=['Astronomy','Map Making']
        self.assertEqual(strategy.pick_tech(names,'science',exploration_goal='sea'),'Map Making')

    def test_scout_guard_is_not_loaded_if_city_would_be_stripped(self):
        b=Bot.__new__(Bot);b.scout_ids={1};b.city_need=Mock(return_value=2)
        c=dict(id=1,name='Rome',x=2,y=3)
        u=dict(id=1,type='Phalanx',x=2,y=3);ship=dict(id=2,type='Trireme',x=2,y=3)
        d=ed.Director();d.missions={2:dict(passenger=1,landing=None)};d.known={(2,3):'L'}
        b.exploration_director=d;b.threats=Mock(return_value=[(c,[],[])])
        s=SimpleNamespace(cities=lambda me:[c],units=lambda me:[u,ship])
        for kind in ('Phalanx','Cavalry'):
            u['type']=kind;b.scout_ids={1};d.missions[2]['passenger']=1
            self.assertIsNone(b.explorer_transport_order(s,1,u,None,[],None));self.assertNotIn(1,b.scout_ids)

    def test_transport_mission_defers_boards_unloads_and_releases_land_scout(self):
        b=Bot.__new__(Bot);b.scout_ids={1};b.turns_seen={1};b.recorder=Mock()
        b.city_need=Mock(return_value=2);b.route_blocks=Mock(return_value=set());b.map_dist=Bot.map_dist
        c=dict(id=1,name='Rome',x=2,y=3)
        u=dict(id=1,type='Militia',x=2,y=3,moves=1,sentry=False)
        ship=dict(id=2,type='Trireme',x=2,y=3,moves=3)
        guards=[dict(id=i,type='Phalanx',x=2,y=3) for i in (3,4)]
        units=[u,ship]+guards
        s=SimpleNamespace(cities=lambda me=None:[c],units=lambda me:units)
        d=ed.Director();d.known={(2,3):'L',(3,3):'W',(4,3):'L'}
        d.missions={2:dict(started=1,passenger=1,landing=None)}
        b.exploration_director=d;b.review_exploration=Mock(return_value=d)
        b.threats=Mock(return_value=[(c,[],guards)])
        self.assertEqual(b.explorer_transport_order(s,1,u,None,[],None),['w'])
        self.assertEqual(b.explorer_transport_order(s,1,u,None,[],None),['space'])
        ship['x']=3
        self.assertEqual(b.explorer_transport_order(s,1,u,None,[],None),['kp6'])
        u.update(x=3,sentry=True)
        self.assertEqual(b.naval_order(s,1,ship),['u'])
        u['sentry']=False
        self.assertEqual(b.explorer_transport_order(s,1,u,None,[],None),['kp6'])
        u['x']=4
        self.assertIsNone(b.explorer_transport_order(s,1,u,None,[],None))
        self.assertIsNone(d.missions[2]['passenger'])

    def test_recurring_staffing_replaces_dead_scout_and_wakes_spare_guard(self):
        b=Bot.__new__(Bot);b.scout_ids={77};b.turns_seen={1};b.recorder=Mock()
        c=dict(id=1,name='Rome',x=2,y=3)
        units=[dict(id=i,type='Phalanx' if i<3 else 'Militia',x=2,y=3,fortified=True) for i in (1,2,3)]
        s=SimpleNamespace(cities=lambda me:[c],units=lambda me:units)
        d=ed.Director();d.report=dict(land_frontiers=3,sea_frontiers=0)
        b.review_exploration=Mock(return_value=d);b.threats=Mock(return_value=[(c,[],units)])
        b.city_need=Mock(return_value=2);b.open_city=Mock(return_value=True)
        self.assertTrue(b.exploration_actions(None,s,1))
        self.assertEqual(b.scout_ids,{3});self.assertEqual(b.exploration_visit['unit_ids'],[3])
        self.assertFalse(b.exploration_actions(None,s,1))
        b.turns_seen.add(2)
        self.assertTrue(b.exploration_actions(None,s,1))

    def test_inactive_field_scout_does_not_fill_exploration_quota_forever(self):
        b=Bot.__new__(Bot);b.scout_ids={9};b.turns_seen={1};b.recorder=Mock()
        c=dict(id=1,name='Rome',x=2,y=3)
        u=dict(id=9,type='Militia',x=6,y=6,fortified=True)
        s=SimpleNamespace(cities=lambda me:[c],units=lambda me:[u])
        d=ed.Director();d.report=dict(land_frontiers=3,sea_frontiers=0)
        b.review_exploration=Mock(return_value=d);b.threats=Mock(return_value=[(c,[],[])])
        b.city_need=Mock(return_value=2);b.open_city=Mock(return_value=False)
        self.assertFalse(b.exploration_actions(None,s,1));self.assertEqual(b.scout_ids,set())

    def test_assigned_cavalry_explores_before_attacker_dispatch(self):
        from test_scouts import ScoutTests
        b,s,info=ScoutTests().setup_city(3)
        u=s.units()[-1];u['type']='Cavalry';info.type='Cavalry'
        b.scout_ids={u['id']};b.counterattack_step=Mock()
        self.assertEqual(b.military_plan(info,(7,5),{(7,5)},None),['kp6'])
        b.explore_keys.assert_called_once();b.counterattack_step.assert_not_called()

    def test_first_scout_wakes_spare_guard_but_does_not_strip_last_guard(self):
        b=Bot.__new__(Bot);b.scout_ids=set();b.turns_seen={1};b.recorder=Mock()
        b.experiment_variant='early_first_scout'
        c=dict(id=1,name='Rome',x=2,y=3,size=1,disorder=False)
        units=[dict(id=i,type='Phalanx',x=2,y=3,fortified=True) for i in (1,2)]
        s=SimpleNamespace(cities=lambda me:[c],units=lambda me:units)
        d=ed.Director();d.report=dict(land_frontiers=3,sea_frontiers=0)
        b.exploration_director=d;b.review_exploration=Mock(return_value=d)
        b.threats=Mock(return_value=[(c,[],units)]);b.city_need=Mock(return_value=2)
        b.open_city=Mock(return_value=True)
        self.assertTrue(b.exploration_actions(None,s,1));self.assertEqual(len(b.scout_ids),1)
        scout=next(iter(b.scout_ids))
        self.assertEqual(b.scout_garrison_need(s,1,c,[],scout),1)
        self.assertEqual(b.scout_garrison_need(s,1,c,[],99),2)
        b.scout_ids.clear();units.pop();d.visit_attempts.clear()
        self.assertFalse(b.exploration_actions(None,s,1));self.assertFalse(b.scout_ids)

    def test_first_scout_retains_normal_guard_requirement_under_risk(self):
        b=Bot.__new__(Bot);b.scout_ids=set();b.experiment_variant='early_first_scout'
        b.city_need=Mock(return_value=2)
        b.exploration_director=SimpleNamespace(report=dict(land_frontiers=3))
        c=dict(id=1,size=1,disorder=False);s=SimpleNamespace(cities=lambda me:[c])
        self.assertEqual(b.scout_garrison_need(s,1,c,[]),1)
        self.assertEqual(b.scout_garrison_need(s,1,c,[{'type':'Legion'}]),2)
        self.assertEqual(b.scout_garrison_need(s,1,dict(c,disorder=True),[]),2)
        self.assertEqual(b.scout_garrison_need(s,1,dict(c,size=3),[]),2)
        b.city_security=SimpleNamespace(recent=lambda c:True)
        self.assertEqual(b.scout_garrison_need(s,1,c,[]),2)

    def test_first_scout_can_leave_with_one_guard_and_is_recalled_for_threat(self):
        from test_scouts import ScoutTests
        b,s,info=ScoutTests().setup_city(2)
        c=s.cities()[0];c['size']=1;c['disorder']=False
        b.experiment_variant='early_first_scout';b.scout_ids={1}
        b.exploration_director=ed.Director();b.exploration_director.report=dict(land_frontiers=3)
        self.assertEqual(b.military_plan(info,(7,5),{(7,5)},None),['kp6'])
        b.threats=lambda *args:[(c,[dict(type='Legion')],s.units())]
        b.explore_keys.reset_mock()
        self.assertEqual(b.military_plan(info,(7,5),{(7,5)},None),['f'])
        self.assertNotIn(1,b.scout_ids);b.explore_keys.assert_not_called()


if __name__=='__main__':unittest.main()
