import unittest,random
from types import SimpleNamespace
from unittest.mock import Mock,patch
import unit_selection,navigation,surprise_attack,diplomacy
from civbot import Bot

class FollowthroughRecoveryTests(unittest.TestCase):
    def pattern(self):
        rng=random.Random(13)
        known={(x,y):('L' if rng.random()<.55 else 'W') for x in range(80) for y in range(50)}
        grid=[[known[(20+x)%80,10+y] for x in range(15)] for y in range(12)]
        return known,grid,dict(x=27,y=16)

    def test_visible_coastline_locates_unit_without_city_or_blink(self):
        k,g,u=self.pattern();r=unit_selection.terrain_selected_position(u,g,k)
        self.assertEqual(r['offset'],(20,10));self.assertEqual(r['position'],(7,6))
        self.assertEqual(r['mismatches'],0)

    def test_small_occlusions_allowed_but_hidden_or_ambiguous_geography_rejected(self):
        k,g,u=self.pattern();g[0][0]='.';g[0][1]='.'
        self.assertIsNotNone(unit_selection.terrain_selected_position(u,g,k))
        self.assertIsNone(unit_selection.terrain_selected_position(u,g,{}))
        self.assertIsNone(unit_selection.terrain_selected_position(u,[['L']*15 for _ in range(12)],{sq:'L' for sq in k}))

    def test_committed_surprise_campaign_has_fixed_not_sliding_deadline(self):
        p=surprise_attack.Policy(1);p.authorized={2:30}
        self.assertTrue(p.commit_campaign(2,29,20));self.assertEqual(p.authorized[2],110)
        self.assertFalse(p.commit_campaign(2,50,20));self.assertEqual(p.authorized[2],110)
        self.assertFalse(p.commit_campaign(2,60,60));self.assertEqual(p.authorized[2],110)
        self.assertFalse(p.commit_campaign(3,50,20));self.assertNotIn(3,p.authorized)
        self.assertFalse(p.commit_campaign(2,110,20))
        self.assertEqual(p.update(1,110,set(),{2})[0],set())

    def test_aggressive_assembly_does_not_wait_for_three_units_to_refuse_verified_peace(self):
        b=Bot.__new__(Bot);b.bot_profile='army-aggressive'
        b.campaign=SimpleNamespace(phase='assembly',members={1:dict(role='attacker')})
        with patch('civbot.diplomacy.campaign_choice',return_value=(0,'continue')) as choose:
            self.assertEqual(b.diplomacy_choice(object(),[167,175]),(0,'continue'));choose.assert_called_once()

    def test_connected_road_route_is_preferred_and_rejected_edges_are_obeyed(self):
        roads={(1,2),(2,1),(3,1),(4,1),(5,2)}
        world=SimpleNamespace(is_land=lambda x,y:1<=x<=5 and 1<=y<=2,has=lambda x,y,flag:(x,y) in roads)
        self.assertEqual(navigation.road_step(world,(1,2),(5,2)),(1,-1))
        self.assertNotEqual(navigation.road_step(world,(1,2),(5,2),blocked_edges={((1,2),(2,1))}),(1,-1))
        self.assertIsNone(navigation.road_step(world,(1,2),(5,2),blocked={(5,2)}))

    def test_campaign_reaches_assault_after_original_surprise_window_expires(self):
        from test_campaign import CampaignTests
        fixture=CampaignTests();fixture.setUp();p=fixture.p
        policy=surprise_attack.Policy(1);policy.authorized={2:30}
        attempted=False
        for turn in range(29,45):
            if p.phase in ('assembly','march'):policy.commit_campaign(2,turn,p.started)
            hostile=policy.update(1,turn,{2},{2})[0]
            p.update(fixture.cities,fixture.units,fixture.enemy,
                dict(me=1,hostile=hostile,mobilize_siege=True,minimum_attackers=1,launch_margin=.8),
                fixture.world,fixture.known,{1:2,2:2},turn)
            if p.phase in ('assembly','march'):policy.commit_campaign(2,turn,p.started)
            for u in fixture.units:
                if u['id'] not in p.members:continue
                order=p.order(u)
                if isinstance(order,tuple):
                    dest=((u['x']+order[0])%80,u['y']+order[1])
                    if dest==(14,10):attempted=True;break
                    u['x'],u['y']=dest
            if attempted:break
        self.assertTrue(attempted)
        self.assertGreaterEqual(turn,30)
        self.assertEqual(p.phase,'march')
        self.assertGreaterEqual(p.retained_defenders(fixture.home),2)
        self.assertFalse(any(e['kind']=='campaign_withdrawal' for e in p.events))

    def worker_bot(self,selected=3,busy=False):
        from civbot import UnitInfo
        import movement
        b=Bot.__new__(Bot);b.turns_seen={1};b.treaty_block=False;b.last_year='640 BC'
        info=UnitInfo(['Roman','Settlers','Moves: 1','Carthage','(Grassland)'])
        unit=dict(id=3,civ=1,type='Settlers',x=18,y=17,moves=1,home=12)
        frame=SimpleNamespace(panel_lines=lambda:info.lines)
        before=SimpleNamespace(selected_unit_id=lambda me:selected,units=lambda me:[unit],native_turn=1)
        after=SimpleNamespace(units=lambda me:[dict(unit,busy=busy)])
        b.read_unit_selection=Mock(return_value=(info,[frame],(2,2),set(),before,1,None))
        b.active_map_pos=Mock(return_value=unit);b.no_progress=Mock();b.no_progress.observe.return_value=False
        b.maybe_manage_city=Mock(return_value=False);b.settler_plan=Mock(return_value=['i'])
        b.pending_job=(3,(18,17),'irrigate');b.grab=Mock(return_value=frame)
        b.snap=Mock(side_effect=[before,after]);b.my_civ=Mock(return_value=1)
        b.press=Mock();b.act=Mock();b.wait_change=Mock(return_value=False);b.recorder=Mock()
        b.state=SimpleNamespace(anchor=None,locate=lambda:False)
        return b,info

    def test_worker_order_is_not_sent_to_a_different_selected_settler(self):
        b,i=self.worker_bot(selected=11)
        b.handle_unit(i);b.press.assert_not_called();b.act.assert_not_called()

    def test_busy_memory_confirms_work_even_when_panel_did_not_change(self):
        b,i=self.worker_bot(busy=True)
        with patch('civbot.time.sleep'):b.handle_unit(i)
        b.press.assert_called_once_with('i');b.act.assert_not_called();b.wait_change.assert_not_called()

    def test_worker_preflight_rejects_irrigation_without_water_before_any_key(self):
        import terrain
        b,i=self.worker_bot();b.bad_jobs=set();b.worker_jobs={3:object()}
        world=SimpleNamespace(terrain=lambda *a:terrain.PLAINS,
            improvements=lambda *a:0,water_access=lambda *a:False)
        with patch('civbot.terrain.read_map',return_value=world):b.handle_unit(i)
        b.press.assert_not_called();b.act.assert_not_called()
        self.assertIn(((18,17),'irrigate'),b.bad_jobs);self.assertNotIn(3,b.worker_jobs)

    def test_irrigation_preflight_does_not_veto_a_strategic_road_without_trade_gain(self):
        import terrain
        b,i=self.worker_bot(busy=True);b.pending_job=(3,(18,17),'road')
        b.settler_plan.return_value=['r']
        world=SimpleNamespace(terrain=lambda *a:terrain.FOREST,improvements=lambda *a:0,water_access=lambda *a:False)
        with patch('civbot.terrain.read_map',return_value=world),patch('civbot.time.sleep'):b.handle_unit(i)
        b.press.assert_called_once_with('r');b.act.assert_not_called()

if __name__=='__main__':unittest.main()
