import unittest
from capture_objective import Tracker

def event(t,owners,army=True):
    world=[dict(id=i,x=10+i,y=10,owner=owner) for i,owner in owners.items()]
    cities=[dict(c,name='City'+str(c['id'])) for c in world if c['owner']==1]
    units=[dict(id=c['id'],x=c['x'],y=c['y'],type='Catapult',attack=6) for c in cities] if army else []
    return dict(type='observation',periodic=True,observation=dict(native_turn=t,clock=dict(native_turn=t),civ=1,year=-4000+20*t,
        cities=cities,units=units,metrics=dict(cities=len(cities)),city_danger=dict(available=True,world_cities=world)))

class CaptureObjectiveTests(unittest.TestCase):
    def test_founded_and_tribal_cities_are_not_captures(self):
        t=Tracker();t.event(event(0,{0:1}));t.event(event(1,{0:1,1:1}));self.assertEqual(t.status()['distinct_enemy_cities_captured'],0)
        t.event(event(2,{0:1,1:1,2:0}));t.event(event(3,{0:1,1:1,2:1}));self.assertEqual(t.status()['distinct_enemy_cities_captured'],0)
    def test_recaptures_never_supply_a_second_distinct_city(self):
        t=Tracker();t.event(event(0,{0:1,1:2}));t.event(event(1,{0:1,1:1}));t.event(event(2,{0:1,1:2}));t.event(event(3,{0:1,1:1}))
        self.assertEqual(t.status()['distinct_enemy_cities_captured'],1)
        t.event(event(4,{0:2,1:1}));t.event(event(5,{0:1,1:1}));self.assertEqual(t.status()['distinct_enemy_cities_captured'],1)
    def test_two_city_capture_and_retention_are_distinct_endpoints(self):
        t=Tracker();t.event(event(0,{0:1,1:2,2:3}));t.event(event(1,{0:1,1:1,2:3}));t.event(event(2,{0:1,1:1,2:1}))
        self.assertTrue(t.status()['two_city_capture_target']);self.assertFalse(t.goal_reached)
        for tick in range(3,13):t.event(event(tick,{0:1,1:1,2:1}))
        self.assertTrue(t.goal_reached);self.assertEqual(t.status()['both_observed_held_turns'],10)
    def test_loss_and_missing_ticks_reset_retention_window(self):
        t=Tracker();t.event(event(0,{0:1,1:2,2:3}));t.event(event(1,{0:1,1:1,2:1}));t.event(event(8,{0:1,1:1,2:1}))
        self.assertEqual(t.status()['both_observed_held_turns'],0)
        t.event(event(9,{0:1,1:2,2:1}));self.assertIsNone(t.held_since)
        t.event(event(10,{0:1,1:1,2:1}));self.assertEqual(t.held_since,10)
    def test_missing_clock_and_uncorroborated_gains_cannot_complete_goal(self):
        t=Tracker();t.event(event(0,{0:1,1:2,2:3},False));t.event(event(1,{0:1,1:1,2:1},False))
        self.assertEqual(t.status()['distinct_enemy_cities_captured'],2);self.assertFalse(t.goal_reached)
        bad=event(20,{0:1,1:1,2:1});bad['observation']['clock']={};t.event(bad);self.assertEqual(t.native,1)
    def test_a_recent_recorded_attack_corrobates_missing_postbattle_unit(self):
        t=Tracker();t.event(event(0,{0:1,1:2},False));t.event(dict(type='campaign_attack_order',target=[11,10]));t.event(event(1,{0:1,1:1},False))
        self.assertTrue(t.status()['captures'][0]['combat_corroborated'])
    def test_distinct_games_never_pool_their_capture_counts(self):
        for _ in range(2):
            t=Tracker();t.event(event(0,{0:1,1:2}));t.event(event(1,{0:1,1:1}));self.assertFalse(t.goal_reached)

if __name__=='__main__':unittest.main()
