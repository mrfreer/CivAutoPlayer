import unittest
from scout_trial import summarize
class ScoutMilestoneTests(unittest.TestCase):
 def test_records_real_dispatch_expansion_and_censors_unplayed_horizons(self):
  def obs(t,x,cities):
   return dict(type='observation',turn=t,observation=dict(metrics=dict(cities=len(cities)),cities=cities,units=[dict(id=2,x=x,y=3)]))
  city=dict(x=2,y=3)
  events=[obs(1,2,[city]),dict(type='exploration_review',turn=1,known_tiles=9),
    dict(type='exploration_order',turn=3,unit_id=2,origin=[2,3]),obs(4,3,[city]),
    obs(50,8,[city,dict(x=7,y=3)]),dict(type='exploration_review',turn=50,known_tiles=80)]
  r=summarize(events)
  self.assertEqual(r['first_scout_order_turn'],3)
  self.assertEqual(r['first_scout_observed_outside_city_turn'],4)
  self.assertEqual(r['second_city_turn'],50)
  self.assertEqual(r['checkpoints']['50']['new_tiles'],71)
  self.assertIsNone(r['checkpoints']['100']['metrics'])
  self.assertIsNone(r['checkpoints']['100']['new_tiles'])
 def test_no_scout_is_missing_not_an_invented_turn_zero(self):
  r=summarize([])
  self.assertIsNone(r['first_scout_order_turn'])
  self.assertIsNone(r['first_scout_observed_outside_city_turn'])
  self.assertEqual(r['exploration_orders'],0)
