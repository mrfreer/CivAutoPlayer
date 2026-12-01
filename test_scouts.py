import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from civbot import Bot
import production


class ScoutTests(unittest.TestCase):
    def setup_city(self, count, fortified=False):
        city = dict(id=1, name="Rome", x=49, y=13, size=3)
        units = [dict(id=i, type="Militia", defence=1, x=49, y=13,
                      fortified=fortified) for i in range(count)]
        state = SimpleNamespace(cities=lambda me=None: [city],
                                units=lambda me=None: units)
        bot = Bot.__new__(Bot)
        bot.snap = lambda **kw: state
        bot.my_civ = lambda s: 1
        bot.active_map_pos = lambda *args: units[-1]
        bot.capital_name = lambda s, me: "Rome"
        bot.threats = lambda s, me: [(city, [], units)]
        bot.last_year = "3400 BC"
        bot.planner = SimpleNamespace(capital="Rome")
        bot.turns_seen = {"3400 BC"}
        bot.reinforce = {}
        bot.garrison = {}
        bot.scout_ids = set()
        bot.weak_city_target = lambda *args, **kw: None
        bot.explore_keys = Mock(return_value=["kp6"])
        info = SimpleNamespace(type="Militia", lines=["Roman", "Militia", "Moves: 1", "Rome"])
        return bot, state, info

    def test_surplus_militia_leaves_even_when_other_defenders_are_awake(self):
        bot, state, info = self.setup_city(3)
        self.assertEqual(bot.military_plan(info, (7, 5), {(7, 5)}, None), ["kp6", "space"])
        self.assertEqual(bot.scout_ids, {2})
        self.assertEqual(bot.scout_shortage(state, 1), 1)

    def test_required_defenders_stay_home(self):
        for count in (1,):
            bot, state, info = self.setup_city(count)
            self.assertEqual(bot.military_plan(info, (7, 5), {(7, 5)}, None), ["f"])
            self.assertEqual(bot.scout_ids, set())
            bot.explore_keys.assert_not_called()

    def test_second_militia_explores_with_one_defender_left(self):
        bot, state, info = self.setup_city(2)
        bot.reinforce[1] = 'Rome'
        self.assertEqual(bot.military_plan(info, (7, 5), {(7, 5)}, None), ['kp6', 'space'])
        self.assertEqual(bot.scout_ids, {1})
        self.assertNotIn(1, bot.reinforce)

    def test_capital_guard_stays_when_city_sprite_is_not_visible(self):
        # A unit can cover the city sprite. Memory still places it in town.
        bot, state, info = self.setup_city(1)
        self.assertEqual(bot.military_plan(info, (7, 5), set(), None), ['f'])
        self.assertEqual(bot.scout_ids, set())
        bot.explore_keys.assert_not_called()

    def test_hidden_city_releases_spare_but_retains_last_militia(self):
        bot, state, info = self.setup_city(2)
        units = state.units()
        self.assertEqual(bot.military_plan(info, (7, 5), set(), None), ['kp6', 'space'])
        units[1]['x'] += 1  # First explorer has actually left the capital.
        bot.active_map_pos = lambda *args: units[0]
        bot.explore_keys.reset_mock()
        self.assertEqual(bot.military_plan(info, (7, 5), set(), None), ['f'])
        self.assertNotIn(0, bot.scout_ids)
        bot.explore_keys.assert_not_called()

    def test_threatened_city_retains_militia(self):
        bot, state, info = self.setup_city(2)
        city = state.cities()[0]
        bot.threats = lambda *a: [(city, [{'type':'Legion'}], state.units())]
        self.assertEqual(bot.military_plan(info, (7, 5), {(7, 5)}, None), ['f'])
        bot.explore_keys.assert_not_called()

    def test_production_and_dispatch_share_two_scout_target(self):
        bot, state, _ = self.setup_city(3)
        city = state.cities()[0]
        state.cities = lambda me=None: [city] * 6
        bot.scout_ids = {0, 99}  # 99 died
        self.assertEqual(bot.scout_shortage(state, 1), 1)
        self.assertEqual(bot.scout_ids, {0})
        self.assertTrue(bot.need_scout(state, 1, "Militia"))
        bot.scout_ids.add(1)
        self.assertFalse(bot.need_scout(state, 1, "Militia"))

    def city_info(self, **kw):
        info = dict(defenders=2, modern=2, n_cities=1, settlers=0, size=2,
                    capital=True, disorder=False, coastal=True, threatened=False,
                    supported=2, cap=3, role="settlers", city_target=4,
                    free_sites=3, need_explorer=True, garrison_target=2)
        return {**info, **kw}

    def test_recorded_rome_state_builds_settlers_instead_of_another_militia(self):
        self.assertEqual(production.choose_by_rules(
            ["Settlers", "Militia", "Barracks"], self.city_info()), "Settlers")

    def test_no_optional_scout_build_when_spare_unit_already_exists(self):
        self.assertEqual(production.choose_by_rules(
            ["Militia", "Library"], self.city_info(
                n_cities=4, role="builder", defenders=3, spare_military=True)), "Library")

    def test_scout_can_be_built_after_expansion_and_garrison_are_covered(self):
        self.assertEqual(production.choose_by_rules(
            ["Militia", "Library"], self.city_info(
                n_cities=4, role="builder", free_sites=0)), "Militia")

    def test_missing_early_founder_precedes_first_scout(self):
        c=self.city_info(defenders=1,modern=1,size=2,supported=1,cap=3,
                         first_scout_priority=True,scout_garrison_target=1)
        self.assertEqual(production.choose_by_rules(['Settlers','Phalanx','Militia','Colossus'],c),'Settlers')
        self.assertEqual(production.choose_by_rules(['Settlers','Phalanx','Militia','Colossus'],
                         dict(c,first_scout_priority=False)),'Settlers')

    def test_first_scout_respects_emergencies_support_and_existing_commitment(self):
        c=self.city_info(defenders=1,modern=1,size=1,supported=1,cap=2,
                         first_scout_priority=True,scout_garrison_target=1)
        names=['Phalanx','Militia','Temple','Colossus']
        self.assertEqual(production.choose_by_rules(names,c),'Militia')
        for overrides in (dict(threatened=True),dict(modern=0),dict(defenders=0)):
            self.assertEqual(production.choose_by_rules(names,dict(c,**overrides)),'Phalanx')
        self.assertEqual(production.choose_by_rules(names,dict(c,disorder=True)),'Temple')
        self.assertNotEqual(production.choose_by_rules(names,dict(c,supported=2)),'Militia')
        for overrides in (dict(spare_military=True),dict(explorer_production_committed=True)):
            self.assertNotEqual(production.choose_by_rules(names,dict(c,**overrides)),'Militia')


if __name__ == "__main__":
    unittest.main()
