import unittest
from types import SimpleNamespace

import navigation
import production
from civbot import Bot


class Land:
    def __init__(self, squares):
        self.squares = set(squares)

    def is_land(self, x, y):
        return (x, y) in self.squares


class NavigationTests(unittest.TestCase):
    def test_detour_around_water_and_blocked_crossing(self):
        world = Land([(10, 10), (11, 10), (12, 10),
                      (10, 11), (11, 12), (12, 11)])
        self.assertEqual(navigation.next_step(world, (10, 10), (12, 10),
                                             {(11, 10)}), (0, 1))

    def test_wrap(self):
        self.assertEqual(navigation.next_step(Land([(0, 5), (79, 5)]),
                                             (0, 5), (79, 5)), (-1, 0))

    def test_no_route_and_blocked_destination(self):
        world = Land([(1, 1), (3, 1)])
        self.assertIsNone(navigation.next_step(world, (1, 1), (3, 1)))
        self.assertIsNone(navigation.next_step(world, (1, 1), (3, 1), {(3, 1)}))

    def test_treaty_blocks_survive_scrolling_and_expire(self):
        bot = Bot.__new__(Bot)
        bot.turns_seen = set(range(10))
        bot.blocked = {(79, 4): 0, (2, 2): -20}
        state = SimpleNamespace(
            cities=lambda: [{"owner": 2, "x": 3, "y": 3}],
            units=lambda: [{"civ": 1, "x": 4, "y": 4},
                           {"civ": 2, "x": 5, "y": 5}])
        self.assertEqual(bot.route_blocks(state, 1), {(79, 4), (3, 3), (5, 5)})
        bot.turns_seen = set(range(21))
        self.assertNotIn((79, 4), bot.route_blocks(state, 1))

    def test_small_capital_keeps_two_defenders(self):
        bot = Bot.__new__(Bot)
        bot.capital_name = lambda s, me: "Rome"
        self.assertEqual(bot.city_need(None, 1, {"name": "Rome", "size": 1}, []), 2)

    def test_full_support_budget_blocks_settler_role(self):
        city = dict(defenders=1, modern=1, n_cities=4, settlers=0,
                    size=2, capital=False, disorder=False, coastal=False,
                    threatened=False, supported=3, cap=3, role="settlers")
        self.assertEqual(production.choose_by_rules(
            ["Settlers", "Phalanx", "Library"], city), "Library")


if __name__ == "__main__":
    unittest.main()
