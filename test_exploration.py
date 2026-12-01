import unittest
import exploration


class ExplorationTests(unittest.TestCase):
    def test_failed_frontier_yields_to_other_target_then_expires(self):
        m=self.split_map()
        # Replay the same target via alternating approaches over several turns.
        target=(10,15)
        for turn,origin,direction in [(1,(10,14),(0,1)),(3,(9,14),(1,1)),(5,(10,14),(0,1))]:
            m.orders[1]=(origin,direction,turn,target)
            failure=m.rejected(1,origin,direction,turn)
        self.assertEqual(failure['cooldown_until'],25)
        self.assertNotEqual(m.choose((10,10),2,turn=6)['target'],target)
        self.assertIn(target,m.target_cooldowns)
        m.choose((10,10),2,turn=25)
        self.assertNotIn(target,m.target_cooldowns)

    def test_stale_or_unrelated_orders_cannot_blacklist_frontier(self):
        m=self.split_map()
        m.orders[1]=((10,10),(0,1),1,(10,15))
        self.assertIsNone(m.rejected(1,(10,10),(0,-1),1))
        m.orders[1]=((10,10),(0,1),1,(10,15))
        self.assertIsNone(m.rejected(1,(10,10),(0,1),2))
        self.assertFalse(m.route_failures)

    def test_cooling_target_can_still_be_crossed_to_reach_other_frontier(self):
        m=self.split_map()
        m.target_cooldowns[(10,14)]=20
        self.assertEqual(m.choose((10,10),1,turn=1)['target'],(10,15))

    def split_map(self):
        m=exploration.Map(20,20)
        m.known={(x,y):'W' for x in range(20) for y in range(20)}
        for y in range(5,16):m.known[10,y]='L'
        del m.known[10,4];del m.known[10,16]
        return m

    def test_two_explorers_choose_separate_north_south_frontiers(self):
        m=self.split_map()
        a=m.choose((10,10),1,turn=1)
        b=m.choose((10,10),2,turn=1)
        self.assertNotEqual(a['target'],b['target'])
        self.assertEqual({a['direction'],b['direction']},{(0,1),(0,-1)})

    def test_expired_assignment_does_not_reserve_frontier_forever(self):
        m=self.split_map()
        m.choose((10,10),1,turn=1)
        m.choose((10,10),2,turn=4)
        self.assertNotIn(1,m.assignments)

    def test_only_one_frontier_can_still_be_shared(self):
        m=self.split_map();m.known[10,4]='W'
        a=m.choose((10,10),1,turn=1)
        b=m.choose((10,10),2,turn=1)
        self.assertEqual(a['target'],b['target'])

    def test_prefers_unknown_frontier_over_nearby_hut(self):
        m=exploration.Map(20,10)
        m.known={(x,y):'W' for x in range(20) for y in range(10)}
        for x in range(3,9):m.known[x,5]='L'
        del m.known[9,5]
        self.assertEqual(m.choose((5,5),1,villages={(4,5)})['direction'],(1,0))

    def test_trial_prioritizes_nearby_hut_over_other_frontier(self):
        m=exploration.Map(20,10)
        m.known={(x,y):'W' for x in range(20) for y in range(10)}
        for x in range(3,9):m.known[x,5]='L'
        del m.known[9,5]
        choice=m.choose((5,5),1,villages={(4,5)},prefer_villages=True)
        self.assertEqual(choice['target'],(4,5));self.assertEqual(choice['direction'],(-1,0))
        self.assertEqual(choice['reason'],'nearby_tribal_village')
        other=m.choose((5,5),2,villages={(4,5)},prefer_villages=True)
        self.assertNotEqual(other['target'],(4,5))

    def test_hut_preference_respects_distance_cooldown_and_rejected_edges(self):
        m=exploration.Map(40,10)
        m.known={(x,y):'W' for x in range(40) for y in range(10)}
        for x in range(1,20):m.known[x,5]='L'
        del m.known[20,5]
        self.assertNotEqual(m.choose((10,5),1,villages={(1,5)},prefer_villages=True)['target'],(1,5))
        m.target_cooldowns[(9,5)]=20
        self.assertNotEqual(m.choose((10,5),1,villages={(9,5)},prefer_villages=True)['target'],(9,5))
        m.target_cooldowns.clear()
        choice=m.choose((10,5),1,villages={(9,5)},prefer_villages=True,edges={((10,5),(9,5))})
        self.assertNotEqual(choice['target'],(9,5))

    def test_hut_preference_routes_only_through_known_land(self):
        m=exploration.Map(20,10);m.known={(5,5):'L',(9,5):'L'}
        self.assertIsNone(m.choose((5,5),1,villages={(9,5)},prefer_villages=True))

    def test_known_viewport_edge_is_not_a_frontier(self):
        m=exploration.Map(20,10)
        m.observe([['L']*20 for _ in range(10)],(0,0))
        self.assertIsNone(m.choose((5,5),1))

    def test_unknown_coast_is_not_used_as_a_land_route(self):
        m=exploration.Map(20,10)
        m.known={(x,y):'W' for x in range(20) for y in range(10)}
        m.known[5,5]='L';m.known[9,5]='L'
        del m.known[10,5]
        self.assertIsNone(m.choose((5,5),1))

    def test_wrapping_and_blocked_edges(self):
        m=exploration.Map(20,10)
        m.known={(x,y):'W' for x in range(20) for y in range(10)}
        m.known[0,5]='L';m.known[19,5]='L';del m.known[18,5]
        self.assertEqual(m.choose((0,5),1)['direction'],(-1,0))
        self.assertIsNone(m.choose((0,5),1,edges={((0,5),(19,5))}))

    def test_scrolling_does_not_erase_observed_terrain(self):
        m=exploration.Map(20,10)
        m.observe([['L','W']],(3,3))
        m.observe([['.','.']],(3,3))
        self.assertEqual(m.known[3,3],'L')
        self.assertEqual(m.known[4,3],'W')

    def test_no_return_to_viewpoint_that_revealed_nothing(self):
        m=exploration.Map(20,10)
        m.known={(x,y):'W' for x in range(20) for y in range(10)}
        m.known[5,5]='L';m.known[6,5]='L';del m.known[7,5]
        m.choose((6,5),1)
        self.assertIsNone(m.choose((5,5),1))

    def test_visited_frontier_is_less_attractive(self):
        m=exploration.Map(20,10)
        m.known={(x,y):'W' for x in range(20) for y in range(10)}
        for x in [4,5,6]:m.known[x,5]='L'
        del m.known[3,5];del m.known[7,5]
        m.visits[1,(6,5)]=10
        self.assertEqual(m.choose((5,5),1)['direction'],(-1,0))

    def test_replanning_without_moving_does_not_count_as_repeat_visits(self):
        m=self.split_map()
        for turn in (1,1,2,3):m.choose((10,10),1,turn=turn)
        self.assertEqual(m.visits[1,(10,10)],1)
        m.choose((10,11),1,turn=3)
        m.choose((10,10),1,turn=4)
        self.assertEqual(m.visits[1,(10,10)],2)

    def test_no_gain_viewpoint_is_shared_but_does_not_prove_exhaustion(self):
        m=self.split_map();m.known[10,4]='W'
        m.choose((10,15),1,turn=1)
        self.assertIsNone(m.choose((10,10),2,turn=1))
        review=exploration.frontier_review(m.known,[(10,10)],width=20,height=20)
        self.assertEqual(review['state'],'pending')

    def test_useful_goal_is_retained_then_released_when_revealed(self):
        m=self.split_map();m.assignments[1]=((10,5),0)
        self.assertEqual(m.choose((10,10),1,turn=1)['target'],(10,5))
        self.assertTrue(m.last_choice[1]['committed'])
        m.known[10,4]='W'
        self.assertEqual(m.choose((10,10),1,turn=2)['target'],(10,15))
        self.assertTrue(m.last_choice[1]['goal_changed'])

    def test_closer_available_teammate_leaves_opposite_frontier_for_us(self):
        m=self.split_map()
        self.assertEqual(m.choose((10,10),1,team={1:(10,10),2:(10,14)})['target'],(10,5))

    def test_cheaper_road_detour_and_rejected_edges(self):
        m=exploration.Map(20,20)
        m.known={(x,y):'W' for x in range(20) for y in range(20)}
        road=[(5,5),(5,4),(6,3),(7,4),(8,5)]
        for sq in road+[(6,5),(7,5)]:m.known[sq]='L'
        del m.known[9,5]
        links=set(zip(road,road[1:]));links|={(b,a) for a,b in list(links)}
        cost=lambda a,b:1 if (a,b) in links else 3
        choice=m.choose((5,5),1,cost=cost)
        self.assertEqual(choice['target'],(8,5))
        self.assertEqual(choice['direction'],(0,-1))
        self.assertEqual(m.last_choice[1]['route_cost'],4)
        choice=m.choose((5,5),1,cost=cost,edges={((5,5),(5,4))})
        self.assertNotEqual(choice['direction'],(0,-1))


if __name__=='__main__':unittest.main()
