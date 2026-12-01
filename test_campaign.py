import unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
import campaign
import terrain
import production


class CampaignTests(unittest.TestCase):
    def setUp(self):
        self.home=dict(id=1, owner=1, x=10, y=10)
        self.target=dict(id=2, owner=2, x=14, y=10)
        self.cities=[self.home,self.target]
        self.units=[self.unit(i,'Phalanx',2) for i in range(3)] + [self.unit(i,'Catapult',6) for i in (3,4)]
        self.enemy=[dict(self.unit(9,'Militia',1),civ=2,x=14)]
        self.known={(x,y):'L' for x in range(9,16) for y in range(9,12)}
        self.world=SimpleNamespace(is_land=lambda *a:True,terrain=lambda *a:terrain.PLAINS)
        self.p=campaign.Campaign()

    def unit(self,i,name,attack):
        return dict(id=i,civ=1,x=10,y=10,type=name,attack=attack,defence=2)

    def update(self,turn=0,hostile=(2,)):
        self.p.update(self.cities,self.units,self.enemy,dict(me=1,hostile=hostile),
                      self.world,self.known,{1:2,2:2},turn)

    def test_launch_preserves_two_home_defenders(self):
        self.update()
        self.assertEqual(self.p.phase,'march')
        self.assertEqual(len(self.p.members),3)
        self.assertEqual(sum(u['type']=='Phalanx' and u['id'] not in self.p.members for u in self.units),2)

    def test_assembly_prefers_existing_army_over_closer_exposed_city(self):
        frontier=dict(id=3,owner=1,x=13,y=10)
        self.cities.insert(1,frontier)
        self.units.append(dict(self.unit(8,'Phalanx',1),x=13))
        self.update()
        self.assertEqual(self.p.base['id'],self.home['id'])
        self.assertEqual(self.p.phase,'march')

    def test_empty_frontier_city_cannot_be_the_staging_base(self):
        self.cities.insert(1,dict(id=3,owner=1,x=13,y=10))
        self.update()
        self.assertEqual(self.p.base['id'],self.home['id'])
        self.assertEqual(self.p.phase,'march')

    def test_target_garrison_is_not_double_counted_as_an_incoming_field_army(self):
        stationed=dict(self.enemy[0],fortified=True)
        mobile=dict(stationed,id=10,x=13,fortified=False)
        entrenched_field=dict(stationed,id=11,x=12)
        self.assertEqual(campaign.field_threats([stationed,mobile,entrenched_field],self.cities,1),
                         [mobile,entrenched_field])
        stationed['fortified']=False
        self.assertIn(stationed,campaign.field_threats([stationed],self.cities,1))

    def test_no_peace_unknown_or_strong_target(self):
        self.update(hostile=()); self.assertEqual(self.p.phase,'idle')
        self.known.pop((14,10)); self.update(); self.assertEqual(self.p.phase,'idle')
        self.known[14,10]='L';self.enemy[0]['defence']=10
        self.update(); self.assertEqual(self.p.phase,'idle')

    def test_no_assumed_empty_city(self):
        self.enemy=[];self.update();self.assertEqual(self.p.phase,'idle')

    def test_two_entrenched_phalanxes_are_eligible_when_four_catapults_can_assault(self):
        self.enemy=[dict(self.enemy[0],type='Phalanx',defence=2,fortified=True,veteran=True),
                    dict(self.enemy[0],id=10,type='Phalanx',defence=2,fortified=True)]
        self.units.extend(self.unit(i,'Catapult',6) for i in (5,6))
        self.update()
        self.assertEqual(self.p.enemy_strength(self.target,self.enemy,self.world),15)
        self.assertEqual(self.p.phase,'march')
        self.assertEqual(sum(r['role']=='attacker' for r in self.p.members.values()),4)

    def test_aggressive_margin_launches_three_catapults_with_guard_and_escort(self):
        self.enemy=[dict(self.enemy[0],type='Phalanx',defence=2,fortified=True,veteran=True),
                    dict(self.enemy[0],id=10,type='Phalanx',defence=2,fortified=True)]
        self.units.append(self.unit(5,'Catapult',6))
        self.update();self.assertEqual(self.p.phase,'idle')
        self.p.update(self.cities,self.units,self.enemy,dict(me=1,hostile={2},launch_margin=1.2),
                      self.world,self.known,{1:2},0)
        self.assertEqual(self.p.phase,'march')
        self.assertEqual(self.p.retained_defenders(self.home),2)
        self.assertEqual(sum(r['role']=='escort' for r in self.p.members.values()),1)

    def test_assembly_demands_only_missing_force(self):
        self.units=self.units[:2];self.update()
        self.assertEqual(self.p.phase,'assembly')
        self.assertEqual(self.p.demand(self.home,{}),'attacker')
        self.assertEqual(self.p.demand(self.home,{'attacker':2}),'escort')
        self.assertIsNone(self.p.demand(self.home,{'attacker':2,'escort':1}))
        self.update(50);self.assertTrue(any(e['kind']=='campaign_withdrawal' for e in self.p.events))

    def test_escort_loss_forces_retreat(self):
        self.update()
        escort=next(i for i,r in self.p.members.items() if r['role']=='escort')
        for u in self.units:
            if u['id'] in self.p.members:u['x']=11
        self.units=[u for u in self.units if u['id']!=escort]
        self.update(1);self.assertTrue(self.p.uncertain)
        self.update(2);self.assertEqual(self.p.phase,'retreat')
        event=next(e for e in reversed(self.p.events) if e['kind']=='campaign_withdrawal')
        self.assertTrue(event['no_escort'])
        self.assertFalse(event['no_attacker'])
        self.assertGreaterEqual(event['attack_strength'],event['required_strength'])

    def test_formation_reaches_city_without_escort_attacking(self):
        self.update()
        for turn in range(1,15):
            for u in self.units:
                self.update(turn)
                step=self.p.order(u)
                if isinstance(step,tuple):
                    u['x']+=step[0];u['y']+=step[1]
                    if self.p.members[u['id']]['role']=='escort':
                        self.assertNotEqual(campaign.location(u),(14,10))
            if any(campaign.location(u)==(14,10) for u in self.units):break
        self.assertTrue(any(campaign.location(u)==(14,10) for u in self.units))

    def test_capture_requires_ownership_and_garrison(self):
        self.update();self.target['owner']=1;self.update(1)
        self.assertEqual(self.p.phase,'hold')
        for u in self.units[:2]:u['x']=14
        self.update(2);self.assertEqual(self.p.phase,'idle')
        self.assertTrue(any(e['kind']=='campaign_city_secured' for e in self.p.events))

    def test_peace_cancels_campaign(self):
        self.update();self.update(1,hostile=())
        self.assertTrue(any(e.get('reason')=='target_now_peaceful' for e in self.p.events))

    def test_dormant_escort_cannot_create_a_phantom_launch(self):
        for u in self.units:
            if u['type']=='Phalanx':u['fortified']=True
        self.update()
        self.assertEqual(self.p.phase,'assembly')
        escort=next(i for i,r in self.p.members.items() if r['role']=='escort')
        self.assertEqual(self.p.activation_ids(),{escort})
        self.assertFalse(any(e['kind']=='campaign_launched' for e in self.p.events))

    def test_parked_member_waits_until_the_party_is_complete_before_activation(self):
        self.units=self.units[:4];self.update()
        self.assertEqual(self.p.phase,'assembly')
        self.assertIn(3,self.p.members)
        self.units[3]['fortified']=True;self.update(1)
        self.assertIn(3,self.p.members)
        self.assertEqual(self.p.demand(self.home,{}),'attacker')
        self.assertEqual(self.p.activation_ids(),set())
        self.units.append(self.unit(4,'Catapult',6));self.update(2)
        self.assertEqual(self.p.activation_ids(),{3})
        self.assertEqual(self.p.phase,'assembly')
        self.units[3]['fortified']=False;self.update(3)
        self.assertEqual(self.p.phase,'march')

    def test_escort_parked_at_the_assault_position_remains_part_of_launched_force(self):
        self.update()
        escort=next(u for u in self.units if self.p.members.get(u['id'],{}).get('role')=='escort')
        escort.update(x=13,y=10,fortified=True)
        self.p.approach=(13,10)
        self.update(1)
        self.assertEqual(self.p.phase,'march')
        self.assertIn(escort['id'],self.p.members)

    def test_replacement_home_guard_precedes_waking_the_waiting_siege(self):
        self.units[0]['x']=11
        for u in self.units[3:]:u['fortified']=True
        self.update()
        self.assertEqual(self.p.phase,'assembly')
        self.assertEqual(self.p.activation_ids(),set())
        self.units=[u for u in self.units if u['id']!=1]
        self.update(1)
        self.assertEqual(self.p.demand(self.home,{}),'escort')
        self.assertEqual(self.p.activation_ids(),set())
        self.units.append(self.unit(6,'Phalanx',2))
        self.units[0]['x']=10;self.update(2)
        self.assertEqual(self.p.activation_ids(),{3,4})
        self.assertEqual(self.p.phase,'assembly')

    def test_reinforced_target_requests_more_attack_strength_beyond_two_units(self):
        for u in self.units[3:]:u['fortified']=True
        self.update();self.enemy[0]['defence']=5;self.update(1)
        self.assertEqual(self.p.demand(self.home,{}),'attacker')
        self.units.append(self.unit(5,'Catapult',6));self.update(2)
        self.assertEqual(sum(r['role']=='attacker' for r in self.p.members.values()),3)
        self.assertEqual(self.p.activation_ids(),{3,4})
        for u in self.units:u['fortified']=False
        self.update(3);self.assertEqual(self.p.phase,'march')

    def test_impossible_reinforcement_exceeds_bounded_force_budget(self):
        for u in self.units[3:]:u['fortified']=True
        self.update();self.enemy[0]['defence']=10
        self.units.extend([self.unit(5,'Catapult',6),self.unit(6,'Catapult',6)])
        self.update(1)
        self.assertEqual(self.p.phase,'retreat')
        self.assertTrue(any(e.get('reason')=='force_budget_insufficient' for e in self.p.events))

    def test_weak_fourth_unit_does_not_cancel_an_army_that_needs_another_catapult(self):
        for u in self.units[3:]:u['fortified']=True
        self.update()
        self.enemy=[dict(self.enemy[0],type='Phalanx',defence=2,fortified=True,veteran=True),
                    dict(self.enemy[0],id=10,type='Phalanx',defence=2,fortified=True)]
        self.units.extend([self.unit(5,'Catapult',6),self.unit(6,'Legion',3)])
        self.update(1)
        self.assertEqual(self.p.phase,'assembly')
        self.assertNotIn(6,self.p.members)
        self.assertEqual(self.p.demand(self.home,{}),'attacker')
        self.units.append(self.unit(7,'Catapult',6));self.update(2)
        for u in self.units:u['fortified']=False
        self.update(3)
        self.assertEqual(self.p.phase,'march')

    def test_assembling_force_can_switch_to_a_weaker_reachable_city(self):
        for u in self.units[3:]:u['fortified']=True
        self.update();members=dict(self.p.members)
        self.enemy[0]['defence']=5
        town=dict(id=3,owner=2,x=13,y=10,size=3)
        self.cities.append(town)
        self.enemy.append(dict(self.unit(10,'Militia',1),civ=2,x=13))
        self.update(1)
        self.assertEqual(self.p.target['id'],3)
        self.assertEqual(self.p.members,members)
        self.assertEqual(self.p.started,0)
        self.assertTrue(any(e['kind']=='campaign_retargeted' for e in self.p.events))

    def test_catapult_leads_assault_with_full_movement_and_escort(self):
        self.units[4]['type']='Cavalry';self.units[4]['attack']=2
        self.update()
        self.assertEqual(self.p.phase,'march')
        for u in self.units:
            if u['id'] in self.p.members:u.update(x=13,y=10,moves=1)
        self.p.approach=(13,10)
        self.update(1)
        siege=self.units[3];backup=self.units[4]
        self.assertEqual(self.p.order(backup),'defer')
        self.assertEqual(self.p.order(siege),(1,0))
        siege['moves']=1/3
        self.assertEqual(self.p.order(siege),'wait')
        self.assertEqual(self.p.order(backup),(1,0))
        for u in self.units:
            if self.p.members.get(u['id'],{}).get('role')=='escort':u['x']=12
        self.assertEqual(self.p.order(backup),'wait')

    def test_followup_survives_loss_if_remaining_catapult_is_still_strong_enough(self):
        self.units[4]['type']='Cavalry';self.units[4]['attack']=2
        self.update()
        self.units=[u for u in self.units if u['id']!=4]
        self.update(1)
        self.assertEqual(self.p.phase,'march')

    def test_shared_route_delivers_siege_and_escort_through_bend(self):
        # A narrow bent corridor: no cross-country route can mask a formation lock.
        path={(10,10),(11,10),(12,10),(12,11),(12,12),(13,12),(14,12)}
        self.known={sq:'L' for sq in path};self.target.update(x=14,y=12)
        self.enemy[0].update(x=14,y=12)
        self.world.is_land=lambda x,y:(x,y) in path
        self.update()
        attacks=[]
        for turn in range(1,20):
            for u in self.units:u['moves']=1
            for u in self.units:
                self.update(turn);step=self.p.order(u)
                if not isinstance(step,tuple):continue
                dest=(u['x']+step[0],u['y']+step[1])
                if dest==campaign.location(self.target):
                    self.assertEqual(self.p.members[u['id']]['role'],'attacker')
                    self.assertEqual(u['type'],'Catapult')
                    attacks.append(u['id']);break
                u.update(x=dest[0],y=dest[1],moves=0)
            if attacks:break
        self.assertTrue(attacks,'The army must reach and issue a city attack')

    def test_resumed_game_uses_explored_routes_without_revealing_unknown_land(self):
        from civbot import Bot
        b=Bot.__new__(Bot);b.bot_profile='army-aggressive';b.state=object()
        b.capital_name=Mock(return_value='Rome')
        b.turns_seen={1};b.scout_ids=set();b.recorder=Mock()
        b.threats=lambda s,me:[(self.home,[],[])]
        b.city_need=lambda *a:2
        s=SimpleNamespace(cities=lambda me=None:[c for c in self.cities if me is None or c['owner']==me],
            units=lambda me=None:self.units if me==1 else self.units+self.enemy,
            diplomacy=lambda *a:dict(war=True,peace=False),
            explored=lambda me,x,y:(x,y) in self.known)
        with patch('civbot.terrain.read_map',return_value=self.world):
            self.assertIsNotNone(b.refresh_campaign(s,1))
            self.assertEqual(b.campaign.phase,'assembly')
            self.assertIsInstance(b.campaign.order(self.units[3]),tuple)
            del b.campaign;self.known.pop((14,10))
            self.assertIsNone(b.refresh_campaign(s,1))
            self.assertEqual(b.campaign.phase,'idle')

    def test_assault_telemetry_records_sent_order_without_claiming_combat_or_capture(self):
        from civbot import Bot,UnitInfo
        b=Bot.__new__(Bot);b.recorder=Mock();b.turns_seen={1};b.verbose=False
        b.moving_unit_id=3
        b.campaign=SimpleNamespace(phase='march',members={3:dict(role='attacker')},target=self.target)
        frame=Mock();frame.is_map_view.return_value=True;frame.has_popup.return_value=False
        info=UnitInfo(['Romans','Catapult','Moves: 1','Rome','(Plains)'])
        frame.panel_lines.return_value=info.lines;b.grab=Mock(return_value=frame)
        b.movement_state=Mock(side_effect=[(13,10,1,1,'Catapult'),(13,10,0,1,'Catapult')])
        b.press=Mock()
        with patch('civbot.time.sleep'):
            self.assertTrue(b.act(info,['kp6']))
        b.press.assert_called_once_with('kp6')
        name=b.recorder.event.call_args.args[0]
        data=b.recorder.event.call_args.kwargs
        self.assertEqual(name,'campaign_attack_order')
        self.assertEqual(data['verification'],'input_sent_not_combat_confirmed')
        self.assertEqual(data['unit_type'],'Catapult')

    def test_city_activation_is_verified_and_never_repeats_a_failed_click(self):
        from civbot import Bot
        b=Bot.__new__(Bot);b.turns_seen={1};b.state=Mock();b.hwnd=123;b.recorder=Mock();b.snapshot=Mock()
        b.campaign=SimpleNamespace(phase='assembly',members={3:dict(role='attacker',type='Catapult')},
                                  base=self.home,started=1,activation_ids=lambda:{3})
        city=dict(self.home,name='Rome')
        unit=dict(self.units[3],fortified=True,sentry=False)
        s=SimpleNamespace(cities=lambda me:[city],units=lambda me:[unit])
        b.snap=Mock(return_value=s);b.my_civ=Mock(return_value=1)
        frame=Mock();frame.is_city_screen.return_value=True
        frame.city_roster_title.return_value='ROME (POP: 10,000)'
        with patch('civbot.winio.click') as click,patch('civbot.time.sleep'):
            self.assertTrue(b.wake_campaign_attacker(frame))
            self.assertFalse(b.recorder.event.call_args.kwargs['verified'])
            self.assertFalse(b.wake_campaign_attacker(frame))
            click.assert_called_once()
            b.campaign_activations=set()
            b.campaign_activation_failures=set()
            click.side_effect=lambda *a:unit.update(fortified=False)
            self.assertTrue(b.wake_campaign_attacker(frame))
            self.assertTrue(b.recorder.event.call_args.kwargs['verified'])
            click.reset_mock();unit['fortified']=True
            b.campaign_activations=set()
            frame.city_roster_title.return_value='FOREIGN CITY'
            self.assertFalse(b.wake_campaign_attacker(frame))
            click.assert_not_called()

    def test_real_city_roster_uses_its_own_font_and_selected_info_tab(self):
        from civbot import Frame
        from PIL import Image
        from pathlib import Path
        with Image.open(Path(__file__).parent/'tests/fixtures/city_roster_rome.png') as im:
            f=Frame(im.convert('RGB').resize((320,200),0))
        self.assertTrue(f.city_roster_title().startswith('ROME (POP:'))
        x,y=next((x,y) for y in range(106,115) for x in range(96,128) if f.px[x,y]==(48,77,178))
        f.img.putpixel((x,y),(0,0,0))
        self.assertIsNone(f.city_roster_title())

    def test_real_byzantium_roster_resolves_missing_letter_but_rejects_ambiguity(self):
        from civbot import Bot
        from test_menus import screen
        title=screen('city_roster_byzantium').city_roster_title()
        city=dict(self.home,name='Byzantium')
        self.assertEqual(Bot.match_roster_city(title,[city]),city)
        self.assertIsNone(Bot.match_roster_city('BY?ANTIUM (POP:10,000)',[city,dict(city,name='Byxantium')]))
        self.assertIsNone(Bot.match_roster_city('????????? (POP:10,000)',[city]))
        self.assertIsNone(Bot.match_roster_city('ROME (POP:10,000)',[city]))

    def test_proactive_roster_visits_preserve_production_and_bound_unverified_opens(self):
        from civbot import Bot
        b=Bot.__new__(Bot);b.turns_seen={1};b.open_city=Mock(return_value=True)
        b.campaign=SimpleNamespace(phase='assembly',members={3:dict(role='attacker',type='Catapult')},
                                  base=self.home,started=1,activation_ids=lambda:{3})
        city=dict(self.home,name='Rome');unit=dict(self.units[3],fortified=True)
        b.snap=Mock(return_value=SimpleNamespace(cities=lambda me:[city],units=lambda me:[unit]))
        b.my_civ=Mock(return_value=1)
        self.assertTrue(b.open_campaign_roster(object()))
        self.assertFalse(b.want_change)
        self.assertFalse(b.open_campaign_roster(object()))
        b.turns_seen.add(2)
        self.assertFalse(b.open_campaign_roster(object()))
        b.turns_seen.add(3)
        self.assertFalse(b.open_campaign_roster(object()))
        b.turns_seen.add(4)
        self.assertTrue(b.open_campaign_roster(object()))
        b.turns_seen.update(range(5,8))
        self.assertFalse(b.open_campaign_roster(object()))
        b.turns_seen.update(range(8,11))
        self.assertTrue(b.open_campaign_roster(object()))
        self.assertEqual(b.open_city.call_count,3)

    def test_production_prefers_campaign_but_respects_support(self):
        from test_counterattack import CounterattackTests
        c=CounterattackTests().context(threatened=False,campaign_role='attacker',counterattackers=1)
        names=['Phalanx','Catapult','Library']
        self.assertEqual(production.choose_by_rules(names,c),'Catapult')
        c['supported']=c['cap']
        self.assertNotEqual(production.choose_by_rules(names,c),'Catapult')

    def test_frontline_city_builds_siege_after_its_garrison_is_ready(self):
        from test_counterattack import CounterattackTests
        c=CounterattackTests().context(threatened=True,campaign_role='attacker',
            counterattackers=1,modern=3,defenders=3,dedicated_defenders=3)
        names=['Phalanx','Catapult','Library']
        self.assertEqual(production.choose_by_rules(names,c),'Catapult')
        c.update(defenders=2,dedicated_defenders=2)
        self.assertEqual(production.choose_by_rules(names,c),'Phalanx')
        c.update(defenders=3,dedicated_defenders=3,disorder=True)
        self.assertEqual(production.choose_by_rules(names+['Temple'],c),'Temple')

    def test_campaign_production_uses_its_reserved_home_guard_requirement(self):
        from test_counterattack import CounterattackTests
        c=CounterattackTests().context(threatened=True,campaign_role='attacker',
            counterattackers=2,modern=2,defenders=4,dedicated_defenders=2,
            capital=False,size=4,garrison_target=3,campaign_garrison_target=1)
        self.assertEqual(production.choose_by_rules(['Phalanx','Catapult','Library'],c),'Catapult')
        c.update(defenders=0,dedicated_defenders=0)
        self.assertEqual(production.choose_by_rules(['Phalanx','Catapult','Library'],c),'Phalanx')


if __name__=='__main__':unittest.main()
