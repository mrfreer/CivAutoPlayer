import unittest
import production
import bot_profiles
import expansion_policy as E
from test_counterattack import CounterattackTests


class EarlyExpansionTests(unittest.TestCase):
    def test_trial_control_is_scoped_to_this_experiment(self):
        self.assertTrue(E.enabled())
        self.assertTrue(E.enabled(dict(rule='donor_safety',variant='control')))
        self.assertFalse(E.enabled(dict(rule='founding_priority',variant='control')))
        self.assertTrue(E.enabled(dict(rule='founding_priority',variant='founding_priority')))

    def test_control_restores_recorded_wonder_and_army_choices(self):
        c=self.context();c.update(size=1,defenders=2,supported=2,cap=2,
            bot_profile='surprise-attack',role='settlers',modern=1,expansion_priority_v2=False)
        self.assertEqual(production.choose_by_rules(
            ['Settlers','Militia','Phalanx','Barracks','Granary','Colossus'],c),'Colossus')
        c.update(size=3,supported=1,cap=4,defenders=1,dedicated_defenders=1,counterattackers=0)
        self.assertEqual(production.choose_by_rules(['Settlers','Phalanx','Catapult'],c),'Catapult')

    def context(self, **changes):
        return CounterattackTests().context(threatened=False, n_cities=1, size=2,
            defenders=1, dedicated_defenders=1, modern=1, supported=1, cap=3,
            free_sites=3, **changes)

    def test_first_four_cities_precede_optional_production_in_every_personality(self):
        for profile in bot_profiles.NAMES:
            if profile=='berzerker':continue  # Explicit all-offense exception.
            for count in (1, 2, 3):
                c=self.context();c.update(n_cities=count, campaign_role='attacker')
                c=bot_profiles.production_context(profile,c)
                with self.subTest(profile=profile,cities=count):
                    self.assertEqual(production.choose_by_rules(
                        ['Phalanx','Catapult','Settlers','Library','Pyramids'],c),
                        'Settlers')

    def test_size_one_capital_does_not_start_wonder_while_waiting_to_grow(self):
        # Actual failed-run conditions: full support and a size-one capital.
        c=self.context();c.update(size=1,defenders=2,supported=2,cap=2,
            bot_profile='surprise-attack',role='settlers',modern=1)
        names=['Settlers','Militia','Phalanx','Barracks','Granary','Colossus']
        self.assertNotIn(production.choose_by_rules(names,c),production.WONDERS)
        names.remove('Granary')
        self.assertEqual(production.choose_by_rules(names,c),'Barracks')

    def test_wonders_remain_available_after_early_expansion(self):
        c=self.context();c.update(n_cities=4,size=4,defenders=2,modern=2,
            role='wonder',free_sites=0,counterattackers=1)
        self.assertEqual(production.choose_by_rules(['Phalanx','Colossus'],c),'Colossus')

    def test_defense_disorder_and_support_still_take_priority(self):
        for change in [dict(defenders=0),dict(modern=0),dict(threatened=True),
                       dict(disorder=True),dict(supported=3),dict(size=1),dict(free_sites=0)]:
            c=self.context();c.update(change)
            self.assertFalse(E.wants_founder(c),change)
        for change,expected in [(dict(defenders=0),'Phalanx'),
                (dict(modern=0),'Phalanx'),(dict(threatened=True),'Phalanx'),
                (dict(disorder=True),'Temple'),(dict(supported=3),'Temple')]:
            c=self.context();c.update(change)
            self.assertEqual(production.choose_by_rules(['Settlers','Phalanx','Temple'],c),expected)

    def test_existing_and_queued_founders_limit_early_push(self):
        c=self.context();c.update(n_cities=3,settlers_building=1)
        self.assertFalse(E.wants_founder(c))
        c.update(settlers_building=0,settlers=1)
        self.assertFalse(E.wants_founder(c))
        c.update(n_cities=1,settlers=1,free_sites=1)
        self.assertFalse(E.wants_founder(c))
        c.update(n_cities=4,settlers=0,free_sites=5)
        self.assertFalse(E.wants_founder(c))
        c.update(n_cities=3,settlers=1,founders=0)
        self.assertTrue(E.wants_founder(c))  # a road worker is not a queued city

    def test_review_reacts_to_growth_but_preserves_investment_and_cooldown(self):
        city=dict(id=1,size=2,disorder=False,shields=0)
        c=dict(cities=[city],units=[],city=city,nearby=[],defenders=[{}],cap=3,
            free_sites=3,production_name='Catapult',settlers_building=0,
            protected=False,turn=20,last_review=0)
        self.assertTrue(E.review_due(**c))
        for changes in [dict(city={**city,'shields':1}),dict(protected=True),
                        dict(last_review=15),dict(production_name='Settlers'),
                        dict(nearby=[{}]),dict(defenders=[])]:
            self.assertFalse(E.review_due(**{**c,**changes}),changes)


if __name__=='__main__':unittest.main()
