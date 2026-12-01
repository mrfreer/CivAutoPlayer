import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace
import expansion_trial
from civbot import Bot


class ExpansionTrialTests(unittest.TestCase):
    def context(self):
        city=dict(id=1,name='Rome',size=3,disorder=False,production=6,shields=0)
        return dict(variant='safe_second_city',cities=[city],units=[],city=city,
            nearby=[],defenders=[{},{}],need=2,cap=4,free_sites=2,
            production_name='Catapult',protected=False,turn=20,last_review=0)

    def test_opt_in_and_safety_gates(self):
        base=self.context()
        self.assertTrue(expansion_trial.review_due(**base))
        for change in [dict(variant='control'),dict(cities=[{},{}]),dict(nearby=[{}]),
                       dict(defenders=[{}]),dict(need=3),dict(free_sites=0),
                       dict(protected=True),dict(production_name='Phalanx'),
                       dict(production_name='Settlers'),dict(last_review=15),
                       dict(units=[dict(type='Settlers')]),
                       dict(units=[dict(type='Militia',home=1)]*4)]:
            self.assertFalse(expansion_trial.review_due(**dict(base,**change)),change)
        for change in [dict(size=1),dict(disorder=True)]:
            self.assertFalse(expansion_trial.review_due(**dict(base,city=dict(base['city'],**change))))

    def test_real_bot_schedules_review_without_forcing_choice(self):
        c=self.context();city=c['city']
        b=Bot.__new__(Bot);b.experiment_variant='safe_second_city';b.turns_seen=list(range(20))
        b.snap=Mock(return_value=SimpleNamespace(cities=lambda me:[city],units=lambda me:[],
            unit_type=lambda kind:dict(name='Catapult')))
        b.my_civ=Mock(return_value=1);b.learn_support=Mock();b.cities_checked=True
        b.last_shields={};b.reviewed_turn={};b.defended_turn={};b.free_sites=2
        b.threats=Mock(return_value=[(city,[],[{},{}])]);b.city_need=Mock(return_value=2)
        b.unit_cap=Mock(return_value=4);b.open_city=Mock(return_value=True);b.recorder=Mock()
        with patch('project_safety.completion',return_value=False):
            self.assertTrue(b.defend_cities(object()))
            b.open_city.assert_called_once()
            self.assertFalse(b.defend_cities(object()))
        self.assertEqual(b.recorder.event.call_args.args[0],'expansion_review')

    def test_normal_bot_reviews_uninvested_build_with_one_defender(self):
        city=dict(id=1,name='Rome',size=2,disorder=False,production=6,shields=0)
        b=Bot.__new__(Bot);b.experiment_variant='control';b.turns_seen=list(range(20))
        b.snap=Mock(return_value=SimpleNamespace(cities=lambda me:[city],units=lambda me:[],
            unit_type=lambda kind:dict(name='Catapult')))
        b.my_civ=Mock(return_value=1);b.learn_support=Mock();b.cities_checked=True
        b.last_shields={};b.reviewed_turn={};b.defended_turn={};b.free_sites=2
        b.threats=Mock(return_value=[(city,[],[{}])]);b.city_need=Mock(return_value=2)
        b.unit_cap=Mock(return_value=3);b.open_city=Mock(return_value=True);b.recorder=Mock()
        with patch('project_safety.completion',return_value=False):
            self.assertTrue(b.defend_cities(object()))
            self.assertFalse(b.defend_cities(object()))
        self.assertEqual(b.recorder.event.call_args.kwargs['variant'],'early_four_cities')


if __name__=='__main__':unittest.main()
