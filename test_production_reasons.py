import copy
import json
from pathlib import Path
import unittest
import production
from test_counterattack import CounterattackTests


class ProductionReasonsTests(unittest.TestCase):
    def context(self,**changes):
        c=CounterattackTests().context(threatened=False,n_cities=4,size=4,defenders=2,
            dedicated_defenders=2,modern=2,supported=2,cap=5,free_sites=5)
        c.update(role='builder',city_target=8,settlers=3,founders=0,
                 settlers_building=0,counterattackers=1,capital=False)
        c.update(changes);return c

    def test_trace_is_observational_on_entire_recorded_corpus(self):
        cases=json.loads((Path(__file__).resolve().parent/'build/speed-first-pass-20261030/decision-corpus.json').read_text())
        for case in cases:
            before=copy.deepcopy(case['context']);trace={}
            pick=production.choose_by_rules(case['options'],case['context'],trace)
            self.assertEqual(pick,case['recorded'])
            self.assertEqual(case['context'],before)
            self.assertEqual(trace['selected'],pick)
            self.assertTrue(trace['winning_rule'])

    def test_road_workers_do_not_fill_three_founder_limit_in_candidate(self):
        names=['Settlers','Phalanx','Library'];c=self.context();a={};b={}
        self.assertEqual(production.choose_by_rules(names,c,a),'Library')
        self.assertEqual(production.choose_by_rules(names,{**c,'founder_counting':True},b),'Settlers')
        self.assertEqual(b['winning_rule'],'further_expansion')
        self.assertEqual(a['expansion']['committed'],3)
        self.assertEqual(b['expansion']['committed'],0)

    def test_capital_growth_reserves_population_without_overriding_defense(self):
        names = ['Settlers', 'Phalanx', 'Library']
        city = self.context(n_cities=2, capital=True, settlers=0)
        self.assertEqual(production.choose_by_rules(names, city), 'Settlers')
        trace = {}
        city['reserve_capital_growth'] = True
        self.assertEqual(production.choose_by_rules(names, city, trace), 'Library')
        self.assertIn('capital_reserved_for_growth', trace['settler_constraints'])
        self.assertEqual(production.choose_by_rules(names, {**city, 'defenders': 0}), 'Phalanx')
    def test_counting_trial_does_not_change_first_four_city_rules(self):
        names=['Settlers','Phalanx','Library']
        for n in (1,2,3):
            c=self.context(n_cities=n)
            self.assertEqual(production.choose_by_rules(names,c),
                production.choose_by_rules(names,{**c,'founder_counting':True}))

    def test_existing_and_queued_founders_and_city_target_still_limit_candidate(self):
        names=['Settlers','Phalanx','Library']
        for change in (dict(founders=3),dict(settlers_building=4),dict(city_target=4),dict(free_sites=0)):
            c=self.context(founder_counting=True,**change)
            self.assertEqual(production.choose_by_rules(names,c),'Library')

    def test_support_size_and_defense_are_not_bypassed(self):
        names=['Settlers','Phalanx','Library','Temple'];c=self.context(founder_counting=True)
        for change,expected,reason in (
            (dict(supported=5),'Temple','unit_support_full'),
            (dict(size=1),'Library','city_size_below_two'),
            (dict(defenders=0),'Phalanx','missing_home_guard'),
            (dict(modern=0),'Phalanx','obsolete_home_guard'),
            (dict(disorder=True),'Temple','city_disorder'),
            (dict(threatened=True,defenders=1),'Phalanx','nearby_hostiles')):
            trace={};pick=production.choose_by_rules(names,{**c,**change},trace)
            self.assertEqual(pick,expected,change)
            self.assertIn(reason,trace['settler_constraints'])

    def test_forced_context_json_can_be_serialized(self):
        trace={};production.choose_by_rules(['Settlers','Phalanx','Library'],self.context(),trace)
        json.dumps(trace,allow_nan=False)

    def test_reflection_compares_research_and_income(self):
        city = self.context(bot_profile='science')
        trace = {}
        baseline = production.choose_by_rules(['Library', 'MarketPlace'], city, trace)
        self.assertEqual(baseline, 'Library')
        pick, review = production.reflect_on_build(baseline, city, trace, treasury=5)
        self.assertEqual(pick, 'MarketPlace')
        self.assertEqual({row['item'] for row in review['candidates']}, {'Library', 'MarketPlace'})
        self.assertEqual(production.reflect_on_build(baseline, city, trace, treasury=100)[0], baseline)

    def test_reflection_preserves_defense_and_founder_priorities(self):
        names = ['Phalanx', 'Settlers', 'Library', 'MarketPlace']
        for city in (self.context(defenders=0), self.context(n_cities=2, settlers=0)):
            trace = {}
            baseline = production.choose_by_rules(names, city, trace)
            self.assertIn(baseline, {'Phalanx', 'Settlers'})
            pick, review = production.reflect_on_build(baseline, city, trace, treasury=0)
            self.assertEqual(pick, baseline)
            self.assertEqual(review['reason'], 'priority_rule_retained')

    def test_reflection_does_not_promote_filtered_or_unneeded_settlers(self):
        city = self.context(bot_profile='science', free_sites=0, supported=5)
        trace = {}
        baseline = production.choose_by_rules(['Library', 'MarketPlace', 'Settlers'], city, trace)
        _, review = production.reflect_on_build(baseline, city, trace, treasury=0)
        self.assertNotIn('Settlers', {row['item'] for row in review['candidates']})


if __name__=='__main__':unittest.main()
