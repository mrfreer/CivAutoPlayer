import unittest
import json
from pathlib import Path
import project_safety
from types import SimpleNamespace
from unittest.mock import Mock, patch

from civbot import Bot


class ProjectTests(unittest.TestCase):
    def test_recorded_95_shield_pyramids_are_preserved_against_legion_and_sail(self):
        r=json.loads((Path(__file__).parent/'tests/fixtures/pyramids-rome-110.json').read_text())
        o=r['observation'];city=o['cities'][0]
        self.assertEqual(city['shields'],95)
        self.assertEqual(len(o['units']),2)
        near=o['city_danger']['hostile_units']
        self.assertTrue(Bot.protect_project(city,near,o['units']))
        # Even when the Legion reaches an adjacent square, the recorded
        # fortified garrison is not outmatched by this screening heuristic.
        legion=next(e for e in near if e['type']=='Legion')
        legion.update(x=city['x']+1,y=city['y'])
        self.assertTrue(Bot.protect_project(city,near,o['units']))
        self.assertFalse(Bot.protect_project(city,[legion],[]))
        strong={**legion,'attack':20}
        self.assertFalse(Bot.protect_project(city,[strong],o['units']))

    def test_ship_alone_and_distant_ground_units_do_not_cancel_project(self):
        city=dict(production=231,shields=95,x=10,y=10)
        self.assertTrue(Bot.protect_project(city,[dict(type='Sail',x=11,y=10,attack=20)],[]))
        self.assertTrue(Bot.protect_project(city,[dict(type='Legion',x=13,y=10,attack=20)],[]))

    def test_shield_drop_from_switch_is_not_completion(self):
        switch=dict(turn=110,to=2,**{'from':231})
        self.assertFalse(project_safety.completion(79,95,2,231,111,switch))
        self.assertFalse(project_safety.completion(79,95,2,231,111))
        self.assertTrue(project_safety.completion(0,19,2,2,115))

    def test_same_unit_production_still_confirms_the_required_menu(self):
        bot, city, state=self.setup_bot()
        city.update(production=2,shields=12)
        state.unit_type=lambda k:dict(name='Phalanx')
        bot.state=None;bot.force_defender={'Rome'}
        bot.planner=SimpleNamespace(chosen={})
        bot.press,bot.wait_change,bot.select_item=Mock(),Mock(),Mock(return_value=True)
        bot.managed={};bot.last_year='1000 BC';bot.production_guard=__import__('diplomacy').ProgressGuard()
        bot.grab=Mock(return_value=SimpleNamespace(is_city_screen=lambda:False))
        with patch('civbot.production.read_menu',side_effect=[('Rome',[('Phalanx',10,100)]),None]),patch('civbot.time.sleep'):
            self.assertTrue(bot.choose_production(object()))
        bot.select_item.assert_called_once()
        bot.press.assert_not_called()
        self.assertTrue(bot.production_trace['unchanged_production'])

    def test_recorded_incident_does_not_open_emergency_production(self):
        r=json.loads((Path(__file__).parent/'tests/fixtures/pyramids-rome-110.json').read_text())
        o=r['observation']
        bot,city,state=self.setup_bot()
        city.clear();city.update(o['cities'][0])
        state.units=lambda *a:o['units']
        bot.threats=lambda *a:[(city,o['city_danger']['hostile_units'],o['units'])]
        self.assertFalse(bot.defend_cities(object()))
        bot.open_city.assert_not_called()
        self.assertEqual(bot.force_defender,set())

    def setup_bot(self, nearby=()):
        city = dict(id=1, name='Rome', production=40, shields=50,
                    buildings=0, disorder=False, size=3)
        state = SimpleNamespace(cities=lambda *a: [city], units=lambda *a: [],
                                civ_name=lambda c: 'Barbarian')
        bot = Bot.__new__(Bot)
        bot.snap = Mock(return_value=state)
        bot.my_civ = Mock(return_value=1)
        bot.learn_support = Mock()
        bot.turns_seen = set(range(10))
        bot.cities_checked = True
        bot.free_sites = 3
        bot.reviewed_turn, bot.templed_turn, bot.defended_turn = {}, {}, {}
        bot.last_shields = {'Rome': 40}
        bot.force_defender, bot.force_temple = set(), set()
        bot.threats = lambda *a: [(city, nearby, [])]
        bot.city_need = lambda *a: 2
        bot.unit_cap = lambda *a: 5
        bot.open_city = Mock(return_value=True)
        return bot, city, state

    def test_peaceful_invested_project_survives_garrison_shortage(self):
        bot, _, _ = self.setup_bot()
        self.assertFalse(bot.defend_cities(object()))
        bot.open_city.assert_not_called()
        self.assertEqual(bot.force_defender, set())

    def test_nearby_enemy_can_interrupt_project_for_defense(self):
        bot, _, _ = self.setup_bot([dict(civ=0, type='Legion')])
        self.assertTrue(bot.defend_cities(object()))
        self.assertEqual(bot.force_defender, {'Rome'})
        bot.open_city.assert_called_once()

    def test_first_city_review_does_not_open_invested_project(self):
        bot, _, _ = self.setup_bot()
        bot.cities_checked = False
        self.assertFalse(bot.defend_cities(object()))
        bot.open_city.assert_not_called()

    def test_build_menu_cancels_routine_change_and_keeps_project(self):
        bot, city, state = self.setup_bot()
        bot.state = None
        bot.force_defender = {'Rome'}
        bot.press, bot.wait_change, bot.select_item = Mock(), Mock(), Mock()
        with patch('civbot.production.read_menu', return_value=(
                'Rome', [('Militia', 10, 100), ('Hanging Gardens', 18, 100)])):
            self.assertTrue(bot.choose_production(object()))
        bot.select_item.assert_not_called()
        bot.press.assert_called_once_with('esc')
        self.assertEqual(bot.force_defender, set())

    def test_completed_building_and_unit_production_are_not_protected(self):
        bot, city, _ = self.setup_bot()
        city.update(production=1)
        self.assertFalse(bot.protect_project(city, []))
        city.update(production=250, buildings=1 << 5)
        self.assertFalse(bot.protect_project(city, []))
        city.update(production=40, shields=0)
        self.assertFalse(bot.protect_project(city, []))
