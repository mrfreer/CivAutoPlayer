import unittest
from calendar_comparison import compare,before_monarchy


class CalendarComparisonTests(unittest.TestCase):
    def obs(self,t,year,cities):
        return dict(type='observation',turn=t,observation=dict(year=year,metrics=dict(cities=cities),techs=[],government='Despotism'))

    def test_skipped_observations_do_not_give_one_arm_extra_game_years(self):
        a=[self.obs(1,-4000,1),self.obs(2,-3960,2),self.obs(3,-3940,3)]
        b=[self.obs(1,-4000,1),self.obs(2,-3980,1),self.obs(3,-3960,2)]
        r=compare(a,b)
        self.assertEqual(r['year'],-3960)
        self.assertEqual(r['arms']['A']['bot_turn'],2)
        self.assertEqual(r['arms']['B']['bot_turn'],3)
        self.assertEqual(r['arms']['A']['metrics']['cities'],2)

    def test_no_interpolation_or_future_checkpoint_is_invented(self):
        self.assertFalse(compare([self.obs(1,-4000,1)],[self.obs(1,-3980,1)])['comparable'])
        r=compare([self.obs(1,-4000,1),self.obs(101,-3900,5)],
                  [self.obs(1,-4000,1),self.obs(2,-3900,5)])
        self.assertEqual(r['year'],-4000)

    def test_pre_intervention_comparison_precedes_either_arm_learning_monarchy(self):
        a=[self.obs(1,-4000,1),self.obs(2,-3980,1),self.obs(3,-3960,2)]
        b=[self.obs(1,-4000,1),self.obs(2,-3980,1),self.obs(3,-3960,2)]
        a[-1]['observation']['techs']=['Monarchy']
        r=before_monarchy(a,b)
        self.assertEqual(r['year'],-3980)
        self.assertEqual(r['before_first_monarchy_known_year'],-3960)
