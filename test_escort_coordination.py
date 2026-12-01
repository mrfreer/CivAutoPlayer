"""Regression of the exposed Catapult step, plus movement-budget simulations."""
import unittest
from types import SimpleNamespace
import campaign


class EscortCoordinationTests(unittest.TestCase):
    def party(self,road=False):
        p=campaign.Campaign();p.phase='march';p.turn=1;p.escort_coordination=True
        p.base=dict(id=1,owner=1,x=10,y=10);p.target=dict(id=2,owner=2,x=15,y=10)
        p.approach=(14,10);p.ours=[p.base];p.cities=[p.base,p.target]
        p.enemies=[];p.hostile={2}
        p.land=SimpleNamespace(is_land=lambda x,y:0<=y<50,has=lambda x,y,flag:road)
        p.world=SimpleNamespace(terrain=lambda *a:0)
        p.units=[dict(id=12,type='Catapult',x=10,y=10,moves=1,attack=6),
                 dict(id=20,type='Phalanx',x=10,y=10,moves=1,attack=1),
                 dict(id=24,type='Catapult',x=10,y=10,moves=1,attack=6)]
        p.members={u['id']:dict(role='escort' if u['id']==20 else 'attacker',type=u['type']) for u in p.units}
        return p

    def test_recorded_exposure_step_is_refused(self):
        p=self.party(True);a,escort,b=p.units
        a.update(x=50,y=29,moves=0);escort.update(x=51,y=30,moves=0)
        b.update(x=51,y=30,moves=2/3);p.approach=(51,33);p.target.update(x=50,y=33)
        self.assertEqual(p.order(b),'wait')
        self.assertEqual(p.events[-1]['reason'],'escort_moves_first')
        self.assertEqual((b['x'],b['y']),(51,30))

    def test_defer_is_bounded_and_resets_next_turn(self):
        p=self.party();u=p.units[0]
        self.assertEqual(p.order(u),'defer')
        self.assertEqual(p.order(u),'wait')
        p.turn+=1
        self.assertEqual(p.order(u),'defer')

    def test_leader_waits_for_exhausted_or_parked_follower(self):
        for changes in ({'moves':0},{'fortified':True},{'busy':True}):
            p=self.party();p.units[0].update(changes)
            self.assertEqual(p.order(p.units[1]),'wait')
            self.assertEqual(p.events[-1]['reason'],'party_movement_exhausted')

    def test_fractional_movement_requires_connected_road(self):
        for road,expected_move in [(False,False),(True,True)]:
            p=self.party(road)
            for u in p.units:u['moves']=1/3
            self.assertEqual(isinstance(p.order(p.units[1]),tuple),expected_move)

    def test_escort_cannot_advance_again_before_arrivals(self):
        p=self.party();leader=p.units[1];step=p.order(leader)
        leader['x']+=step[0];leader['y']+=step[1]
        self.assertEqual(p.order(leader),'defer')
        self.assertEqual(p.order(leader),'wait')

    def test_follower_joins_actual_escort_position_and_honors_rejected_edge(self):
        p=self.party();p.units[1]['x']=11
        self.assertEqual(p.order(p.units[0]),(1,0))
        self.assertEqual(p.order(p.units[0],edges=[((10,10),(11,10))]),'wait')
        self.assertEqual(p.events[-1]['reason'],'escort_reunion_route_blocked')

    def test_unknown_identity_still_prevents_movement(self):
        p=self.party();p.uncertain=True
        self.assertEqual(p.order(p.units[1]),'wait')
        self.assertEqual(p.events[-1]['reason'],'unit_identity_unconfirmed')

    def test_knights_inside_target_city_block_exposed_stack_approach(self):
        p = self.party()
        p.enemies = [dict(civ=2, type='Knights', attack=4, x=15, y=10, moves=0)]
        self.assertEqual(p.order(p.units[1]), 'wait')
        self.assertEqual(p.events[-1]['reason'], 'unsafe_field_stack')
        p.units[1].update(x=14, y=10)
        p.units[0].update(x=13, y=10, moves=1/3)
        self.assertEqual(p.order(p.units[0]), 'wait')
        self.assertEqual(p.events[-1]['reason'], 'unsafe_field_stack')

    def arrival_party(self):
        p = self.party(road=True)
        p.attack_on_arrival = True
        for unit in p.units:
            unit.update(x=13, y=10)
        p.units[0].update(type='Knights', moves=2)
        p.members[12]['type'] = 'Knights'
        return p

    def test_arrival_assault_holds_reserve_and_verifies_position_and_budget(self):
        p = self.arrival_party()
        lead, escort, siege = p.units
        lead['moves'] = 1
        self.assertEqual(p.order(lead), 'wait')
        self.assertEqual(p.events[-1]['reason'], 'insufficient_arrival_movement')
        lead['moves'] = 2
        step = p.order(lead)
        self.assertIsInstance(step, tuple)
        self.assertEqual(p.order(siege), 'wait')
        self.assertEqual(p.order(escort), 'wait')
        self.assertEqual(p.order(lead), 'wait')
        self.assertEqual(p.events[-1]['reason'], 'assault_arrival_unverified')
        lead.update(x=13 + step[0], y=10 + step[1], moves=5/3)
        attack = p.order(lead)
        self.assertEqual((lead['x'] + attack[0], lead['y'] + attack[1]), (15, 10))
        self.assertEqual(p.events[-1]['kind'], 'campaign_arrival_attack_selected')

    def test_arrival_assault_waits_for_field_clearance(self):
        p = self.arrival_party()
        p.land.is_land = lambda x, y: y == 10
        lead = p.units[0]
        p.enemies = [dict(civ=2, type='Knights', x=14, y=10, attack=4, defence=2)]
        self.assertEqual(p.order(lead), (1, 0))
        self.assertEqual(p.events[-1]['kind'], 'campaign_interception_selected')
        self.assertEqual(p.order(p.units[1]), 'wait')
        self.assertEqual(p.events[-1]['reason'], 'no_safe_arrival_window')
        p.enemies.clear()
        self.assertEqual(p.order(lead), (1, 0))
        self.assertEqual(p.events[-1]['kind'], 'campaign_arrival_step_selected')

    def test_wrapped_follow_step(self):
        p=self.party();p.units[0]['x']=79;p.units[1]['x']=0
        self.assertEqual(p.order(p.units[0]),(1,0))

    def test_road_and_offroad_party_reaches_assault_without_split_end_turn(self):
        for road in (False,True):
            for order in ([0,1,2],[2,0,1],[1,2,0]):
                p=self.party(road);attacked=False
                for turn in range(1,9):
                    p.turn=turn
                    for u in p.units:u['moves']=1
                    queue=[p.units[i] for i in order];actions=0
                    while queue:
                        actions+=1;self.assertLess(actions,80,'Wait cycling must be bounded')
                        u=queue.pop(0)
                        if u['moves']<=1e-9:continue
                        step=p.order(u)
                        if step=='defer':queue.append(u);continue
                        if not isinstance(step,tuple):u['moves']=0;continue
                        dest=((u['x']+step[0])%80,u['y']+step[1])
                        if dest==campaign.location(p.target):
                            self.assertEqual(p.members[u['id']]['role'],'attacker')
                            self.assertEqual(campaign.location(p.units[1]),campaign.location(u))
                            attacked=True;break
                        u.update(x=dest[0],y=dest[1],moves=max(0,u['moves']-(1/3 if road else 1)))
                        if u['moves']>1e-9:queue.insert(0,u)
                    if attacked:break
                    self.assertEqual(len({campaign.location(u) for u in p.units}),1)
                self.assertTrue(attacked,'Coordination must still deliver an assault')
