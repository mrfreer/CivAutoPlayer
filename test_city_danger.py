import json
from types import SimpleNamespace

import numpy as np

import city_danger_data as dataset
import city_danger_model as model
from experiments import OBSERVATION_MODE, danger_telemetry
from test_experiments import RecorderFixture


def city():
    return dict(id=1,x=10,y=10,name='Rome',size=2,owner=1,
                disorder=False,shields=10,food=4)


def obs(present=True, rich=True):
    return dict(year=-4000,civ=1,cities=[city()] if present else [], units=[],
        government='Despotism',gold=10,techs=['Alphabet'],
        city_danger={'version':1,'available':rich,'hostile_units':[],
                     'world_cities':[{**city(),'owner':1 if present else 2}]})


def event(turn, present=True, rich=True):
    return dict(type='observation',turn=turn,observation_id=f'o{turn}',
                periodic=True,observation=obs(present,rich))


class DangerTests(RecorderFixture):
    def test_fast_threshold_matches_exhaustive_original_including_ties(self):
        rng=np.random.default_rng(42)
        for _ in range(20):
            y=rng.integers(0,2,30).tolist()
            p=np.round(rng.random(30),1)
            choices=[(model.metrics(y,p,float(t)),float(t))
                     for t in sorted(set(p.tolist()+[.5]))]
            expected=max(choices,key=lambda x:(x[0]['f1'],x[0]['precision'],x[1]))[1]
            self.assertEqual(model.choose_threshold(y,p)[0],expected)

    def test_frozen_split_rejects_overlap_omissions_and_eval_leakage(self):
        rows=[{'game_id':'a','declared_split':'train'},
              {'game_id':'b','declared_split':'eval'}]
        good={'train':['a'],'validation':[],'test':['b']}
        self.assertEqual(model.validate_split(rows,good),good)
        for bad in ({'train':['a','b'],'validation':[],'test':['b']},
                    {'train':['a'],'validation':[],'test':[]},
                    {'train':['b'],'validation':[],'test':['a']}):
            with self.assertRaises(ValueError):
                model.validate_split(rows,bad)

    def meta(self):
        return {'run_id':'game1','observation_mode':OBSERVATION_MODE,'code':{'id':'test'}}

    def test_capture_at_horizon_is_positive_and_terminal_tail_is_censored(self):
        events=[event(i,present=i<4) for i in range(1,6)]
        rows, _=dataset.episode_rows(self.meta(),events,{},horizon=3)
        self.assertEqual([r['turn'] for r in rows],[1,2,3])
        self.assertTrue(all(r['label_capture_within_horizon']==1 for r in rows))
        self.assertEqual(len({r['capture_event_id'] for r in rows}),1)

    def test_safe_label_requires_full_future_window(self):
        rows, discarded=dataset.episode_rows(self.meta(),[event(i) for i in range(1,5)],{},horizon=3)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['label_capture_within_horizon'],0)
        self.assertEqual(discarded['censored_or_gap'],3)

    def test_unknown_disappearance_and_time_gaps_are_not_safe_labels(self):
        rows, discarded=dataset.episode_rows(self.meta(),
            [event(i,present=i<3,rich=False) for i in range(1,5)],{},horizon=3)
        self.assertEqual(rows,[])
        self.assertGreater(discarded['ambiguous_disappearance'],0)
        rows, _=dataset.episode_rows(self.meta(),[event(1),event(3),event(4)],{},horizon=3)
        self.assertEqual(rows,[])

    def test_decision_observations_do_not_count_as_extra_turns(self):
        bad=event(1,False)
        bad['observation_id']='decision-state'
        events=[bad,{'type':'decision','observation_id':'decision-state'},event(1)]
        self.assertEqual(len(dataset.timeline(events)[1]['cities']),1)

    def test_capture_log_supports_foreign_owner_but_not_destruction(self):
        path=self.root/'bot.log'
        path.write_text('12:00:00 CHRONICLE 4000 BC: LOST Rome (size 2) to Greeks; defenders last turn: NONE\n'
                        '12:00:01 CHRONICLE 3980 BC: LOST Rome (size 1) to nobody (destroyed); defenders last turn: NONE')
        log=dataset.captures_in_log(path)
        self.assertIn((-4000,'Rome'),log)
        self.assertNotIn((-3980,'Rome'),log)
        rows,_=dataset.episode_rows(self.meta(),[event(1,rich=False),event(2,False,False)],log,horizon=3)
        self.assertEqual(rows[0]['label_capture_within_horizon'],1)

    def test_missing_enemy_data_is_unavailable_not_a_safe_baseline(self):
        features, baseline=dataset.features(obs(rich=False),city())
        self.assertIsNone(baseline)
        self.assertNotIn('enemies_3',features)
        self.assertEqual(set(features),set(dataset.OWN_FEATURES))
        _,baseline=dataset.features(obs(),city())
        self.assertEqual(baseline,0)

    def test_telemetry_wraps_map_and_excludes_peaceful_or_distant_units(self):
        home={**city(),'x':0}
        def unit(civ,x,y):
            return dict(civ=civ,type='Legion',x=x,y=y,attack=3,defence=1)
        state=SimpleNamespace(diplomacy=lambda me,c:{'peace':c==2},
            units=lambda:[unit(0,79,10),unit(2,1,10),unit(3,30,30)],cities=lambda:[home])
        telemetry=danger_telemetry(state,1,[home])
        self.assertTrue(telemetry['available'])
        self.assertEqual([u['civ'] for u in telemetry['hostile_units']],[0])

    def test_game_splits_are_disjoint_and_eval_games_cannot_train(self):
        rows=[]
        for i in range(15):
            for _ in range(2):
                rows.append(dict(game_id=f'game{i}',declared_split='eval' if i==0 else 'train',
                                 label_capture_within_horizon=int(i<5)))
        split=model.split_games(rows)
        self.assertNotIn('game0',split['train'])
        self.assertIn('game0',split['test'])
        all_games=split['train']+split['validation']+split['test']
        self.assertEqual(len(set(all_games)),len(all_games))
        self.assertEqual(len(all_games),15)

    def test_model_learns_training_signal_with_training_only_normalization(self):
        x=np.array([[-3],[-2],[-1],[1],[2],[3]],dtype=float)
        y=np.array([0,0,0,1,1,1],dtype=float)
        fitted=model.fit(x,y,[str(i) for i in range(6)],epochs=500)
        fitted['feature_names']=['size']
        self.assertEqual(fitted['mean'],[0])
        self.assertLess(fitted['loss_final'],fitted['loss_initial'])
        self.assertGreater(model.predict(fitted,{'size':3}),model.predict(fitted,{'size':-3}))
        self.assertAlmostEqual(model.predict(fitted,{'size':0}),.5)

    def test_metrics_do_not_invent_recall_and_handle_tied_scores(self):
        self.assertIsNone(model.metrics([0,0],[.1,.2],.5)['recall'])
        metrics=model.metrics([0,1,0,1],[.5]*4,.5)
        self.assertEqual(metrics['roc_auc'],.5)
        self.assertEqual(metrics['average_precision'],.5)

    def test_legacy_captures_without_evidence_are_excluded(self):
        after=obs(False,False)
        self.assertIsNone(dataset.capture_evidence(after,city(),{}))
