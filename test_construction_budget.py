import copy
import unittest
from pathlib import Path
from PIL import Image
import construction_budget
import production
from civbot import Frame


def context(**changes):
    city = dict(defenders=2, modern=2, n_cities=5, settlers=3, size=4,
                capital=False, disorder=False, coastal=False, threatened=False,
                supported=2, cap=5, dedicated_defenders=2, counterattackers=1,
                free_sites=0, bot_profile='science', stored_shields=0,
                build_turns={'University': 40, 'Granary': 15})
    city.update(changes)
    return city


class ConstructionBudgetTests(unittest.TestCase):
    def test_shorter_optional_build_and_control(self):
        names = ['University', 'Granary']
        city = context()
        before = copy.deepcopy(city)
        self.assertEqual(production.choose_by_rules(names, {**city, 'construction_budget': False}), 'University')
        trace = {}
        self.assertEqual(production.choose_by_rules(names, city, trace), 'Granary')
        self.assertEqual(trace['winning_rule'], 'construction_budget')
        self.assertEqual(trace['construction_budget']['selected_turns'], 15)
        self.assertEqual(city, before)

    def test_emergency_and_expansion_priorities(self):
        names = ['Phalanx', 'Settlers', 'Temple', 'University', 'Granary']
        for changes, expected in [({'defenders': 0}, 'Phalanx'),
                                  ({'disorder': True}, 'Temple'),
                                  ({'threatened': True, 'defenders': 1}, 'Phalanx'),
                                  ({'n_cities': 2, 'settlers': 0, 'free_sites': 5}, 'Settlers')]:
            with self.subTest(changes=changes):
                self.assertEqual(production.choose_by_rules(names, context(**changes)), expected)

    def test_uncertainty_investment_and_campaign_preserve_choice(self):
        for changes in ({'stored_shields': 1}, {'stored_shields': None},
                        {'campaign_role': 'attacker'}, {'army_production_role': 'escort'},
                        {'build_turns': {}}, {'build_turns': {'University': '?', 'Granary': 10}},
                        {'build_turns': {'University': 40, 'Granary': True}},
                        {'build_turns': {'University': 40, 'Granary': 0}},
                        {'build_turns': {'University': 30, 'Granary': 15}},
                        {'build_turns': {'University': 40, 'Granary': 16}}):
            with self.subTest(changes=changes):
                self.assertEqual(production.choose_by_rules(['University', 'Granary'], context(**changes)), 'University')

    def test_cannot_introduce_filtered_or_unlisted_options(self):
        self.assertEqual(production.choose_by_rules(['University'], context()), 'University')
        result, _ = construction_budget.reconsider('University', 'science_research',
            [('Granary', 'riot_relief')], context())
        self.assertEqual(result, 'University')

    def test_real_menu_retains_navigation_and_reads_turns(self):
        frame = Frame(Image.open(Path(__file__).parent / 'tests/fixtures/delphi-production-stalled.png')
                      .convert('RGB').resize((320, 200), Image.Resampling.NEAREST))
        city, items = production.read_menu(frame)
        self.assertEqual(city, 'DELPHI')
        self.assertTrue(items.turns)
        self.assertEqual(items.turns['Phalanx'], 20)
        self.assertEqual(items.turns['Granary'], 60)
        # The saved OCR reads these durations as ?O, so do not guess them.
        self.assertNotIn('Library', items.turns)
        self.assertNotIn('MarketPlace', items.turns)
        self.assertTrue(all(type(n) is int and n >= 0 for n in items.turns.values()))
        self.assertTrue(set(items.turns).issubset({row[0] for row in items}))


if __name__ == '__main__':
    unittest.main()
