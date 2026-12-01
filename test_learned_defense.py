from pathlib import Path
import json,tempfile,unittest
from test_city_danger import event,obs,city
import city_danger_data as data
from learned_defense_data import canonical_events,VERSION
from learned_defense import Advisor

class NativeLabelsTests(unittest.TestCase):
    def test_labels_follow_actual_ticks_across_calendar_step(self):
        events=[]
        for ordinal,(native,year,present) in enumerate(((249,980,True),(250,1000,True),(251,1010,False)),1):
            e=event(ordinal,present);e['observation']['year']=year;e['observation']['native_turn']=native;events.append(e)
        normalized,audit=canonical_events(events)
        self.assertEqual([e['turn'] for e in normalized],[250,251,252])
        rows,_=data.episode_rows(dict(run_id='test',observation_mode=data.OBSERVATION_MODE),normalized,{},horizon=2)
        self.assertEqual([r['label_capture_within_horizon'] for r in rows],[1,1])
        self.assertEqual(audit['native_counter'],3)
    def test_legacy_year_reconstruction_does_not_fill_missing_ticks(self):
        events=[event(1),event(2)];events[0]['observation']['year']=-4000;events[1]['observation']['year']=-3960
        normalized,audit=canonical_events(events)
        self.assertEqual([e['turn'] for e in normalized],[1,3])
        rows,_=data.episode_rows(dict(run_id='test',observation_mode=data.OBSERVATION_MODE),normalized,{},horizon=2)
        self.assertEqual(rows,[]);self.assertEqual(audit['decoded_year_reconstruction'],2)
    def test_mismatched_native_year_is_rejected_and_regression_stops_game(self):
        e=event(1);e['observation'].update(native_turn=2,year=-4000)
        normalized,audit=canonical_events([e]);self.assertEqual(normalized,[]);self.assertEqual(audit['invalid_clock'],1)
        a=event(1);a['observation']['year']=-3980
        with self.assertRaises(ValueError):canonical_events([a,event(2)])

class LearnedDefenseTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir=Path(__file__).parent/'build');self.path=Path(self.temp.name)/'model.json'
        n=len(data.OWN_FEATURES)
        self.model=dict(kind='city_capture_logistic_regression',schema_version=1,horizon=10,
            observation_mode=data.OBSERVATION_MODE,label_accounting=VERSION,feature_names=data.OWN_FEATURES,
            feature_set='own',mean=[0]*n,scale=[1]*n,coefficients=[0,-1]+[0]*(n-2),intercept=1,threshold=.5,deployment_allowed=False)
        self.save()
    def tearDown(self):self.temp.cleanup()
    def save(self):self.path.write_text(json.dumps(self.model))
    def test_frozen_logistic_score_changes_with_garrison_and_is_shadow_only(self):
        advisor=Advisor(self.path);o=obs();empty=advisor.score(o)[0]
        o['units']=[dict(id=i,type='Phalanx',defence=2,x=10,y=10,home=1) for i in (1,2)]
        guarded=advisor.score(o)[0]
        self.assertTrue(empty['alert']);self.assertFalse(guarded['alert']);self.assertGreater(empty['score'],guarded['score'])
        self.assertFalse(advisor.identity()['changes_game_actions']);self.assertEqual(advisor.identity()['mode'],'shadow')
    def test_missing_enemy_features_are_not_treated_as_zero_threat(self):
        n=len(data.TACTICAL_FEATURES);self.model.update(feature_names=data.TACTICAL_FEATURES,feature_set='tactical',mean=[0]*n,scale=[1]*n,coefficients=[0]*n);self.save()
        result=Advisor(self.path).score(obs(rich=False))[0];self.assertFalse(result['available'])
    def test_runtime_requires_native_clock_and_scores_once_per_tick(self):
        a=Advisor(self.path);o=obs();self.assertIsNone(a.observe(o))
        o.update(native_turn=2,clock=dict(native_turn=2,elapsed_turns=0))
        self.assertEqual(a.observe(o)['native_turn'],2);self.assertIsNone(a.observe(o))
        o.update(native_turn=1,clock=dict(native_turn=1));self.assertIsNone(a.observe(o))
    def test_rejects_legacy_labels_bad_scales_and_nonfinite_weights(self):
        for field,value in [('label_accounting','legacy'),('scale',[0]*len(data.OWN_FEATURES)),('intercept',float('nan'))]:
            original=self.model[field];self.model[field]=value;self.save()
            with self.assertRaises(ValueError):Advisor(self.path)
            self.model[field]=original

if __name__=='__main__':unittest.main()
