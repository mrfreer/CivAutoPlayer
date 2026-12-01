import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch,Mock
import campaign

class CampaignReasonTests(unittest.TestCase):
    def setup_party(self):
        p=campaign.Campaign();p.phase='march';p.turn=5;p.hostile={2}
        p.base=dict(id=1,owner=1,x=10,y=10);p.target=dict(id=2,owner=2,x=14,y=10)
        p.cities=[p.base,p.target];p.ours=[p.base];p.enemies=[]
        p.units=[dict(id=1,type='Catapult',x=13,y=10,moves=1,attack=6),
                 dict(id=2,type='Phalanx',x=13,y=10,moves=1,attack=1)]
        p.members={1:dict(role='attacker'),2:dict(role='escort')};p.approach=(13,10)
        p.land=SimpleNamespace(is_land=lambda *a:True);p.world=SimpleNamespace(terrain=lambda *a:0)
        return p

    def check(self,p,u,action,reason):
        self.assertEqual(p.order(u),action)
        e=p.events[-1];self.assertEqual(e['kind'],'campaign_order_blocked')
        self.assertEqual(e['reason'],reason);json.dumps(e)
        return e

    def test_escort_missing_and_low_movement_are_distinct(self):
        p=self.setup_party();p.units[1]['x']=12
        self.check(p,p.units[0],'wait','escort_not_at_assault_square')
        p.units[1]['x']=13;p.units[0]['moves']=.5
        self.check(p,p.units[0],'wait','insufficient_movement')

    def test_escort_holds_and_duplicate_trace_is_bounded(self):
        p=self.setup_party();u=p.units[1]
        self.check(p,u,'wait','escort_holding_approach');n=len(p.events)
        p.order(u);self.assertEqual(len(p.events),n)
        p.turn+=1;p.order(u);self.assertEqual(len(p.events),n+1)

    def test_formation_block_reports_proposed_move_and_distance(self):
        p=self.setup_party();p.units[0]['x']=10;p.units[1]['x']=13
        with patch('campaign.navigation.road_step',return_value=(1,0)):
            e=self.check(p,p.units[0],'wait','formation_spacing')
        self.assertEqual(e['proposed_destination'],(11,10))
        self.assertEqual(e['companion_distances'],[dict(unit_id=2,distance=2)])

    def test_route_search_failure_is_not_labeled_enemy_or_impossible(self):
        p=self.setup_party();p.units[0]['x']=10
        with patch('campaign.navigation.road_step',return_value=None):
            self.check(p,p.units[0],'wait','no_route_with_current_constraints')

    def test_stronger_attacker_deferral_names_lead(self):
        p=self.setup_party();p.units.append(dict(p.units[0],id=3,attack=10))
        p.members[3]=dict(role='attacker')
        e=self.check(p,p.units[0],'defer','stronger_attacker_first')
        self.assertEqual(e['lead_unit_id'],3)

    def test_uncertain_identity_and_no_approach(self):
        p=self.setup_party();p.uncertain=True
        self.check(p,p.units[0],'wait','unit_identity_unconfirmed')
        p.uncertain=False;p.approach=None;p.land.is_land=lambda *a:False
        self.check(p,p.units[0],'wait','no_reachable_approach')

    def test_moves_are_not_changed_or_reported_as_blocked(self):
        p=self.setup_party()
        with patch('campaign.navigation.road_step',return_value=(1,0)):
            self.assertEqual(p.order(p.units[0]),(1,0))
        self.assertFalse(p.events)

    def test_event_flush_records_once(self):
        from civbot import Bot
        b=Bot.__new__(Bot);b.campaign=self.setup_party();b.recorder=Mock()
        b.campaign.order(b.campaign.units[1])
        b.flush_campaign_events();b.flush_campaign_events()
        b.recorder.event.assert_called_once()
        self.assertEqual(b.recorder.event.call_args.args[0],'campaign_order_blocked')
