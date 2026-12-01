import json
from types import SimpleNamespace
from unittest.mock import Mock, patch

import evaluate
import outcomes
import production_memory as memory
from experiments import OBSERVATION_MODE
from test_experiments import RecorderFixture, observation


class LearningTests(RecorderFixture):
    def test_user_verified_defeat_scene_is_preserved_in_summary(self):
        recorder = self.recorder()
        recorder.observe(observation(), 1)
        recorder.confirmed_defeat = True
        recorder.visual_defeat_evidence = {'kind': 'archaeology_epilogue', 'asset': 'ARCH.PIC',
            'observations': 2, 'artwork_agreement': 1.0,
            'interpretation_source': 'user_confirmed_scene_meaning'}
        recorder.finish('defeat')
        summary = json.loads((recorder.directory / 'summary.json').read_text())
        self.assertTrue(summary['terminated'])
        self.assertEqual(summary['defeat_evidence']['kind'], 'archaeology_epilogue')
        self.assertEqual(summary['outcome']['outcome'], 'confirmed_defeat')

    def test_legacy_defeat_is_unknown_until_human_confirmation(self):
        meta, summary = {'turn_limit': 300}, {'reason':'defeat','terminated':True}
        self.assertEqual(outcomes.classify(meta, summary)['outcome'], 'unknown')
        label = {'source':'human','evidence':'Watched barbarians take Rome.',
                 'outcome':'confirmed_defeat'}
        self.assertEqual(outcomes.classify(meta, summary, label)['outcome'], 'confirmed_defeat')
        self.assertEqual(outcomes.classify(meta, {'reason':'game_exited'})['outcome'], 'unknown')

    def test_settlers_or_single_empty_observation_do_not_confirm_defeat(self):
        recorder = self.recorder()
        recorder.observe(observation(), 1)
        empty = observation(0)
        empty['units'] = [{'type':'Settlers'}]
        recorder.observe(empty, 2)
        self.assertFalse(recorder.confirmed_defeat)
        empty['units'] = []
        recorder.observe(empty, 3)
        recorder.observe(empty, 3)
        self.assertFalse(recorder.confirmed_defeat)
        recorder.observe(observation(), 4)
        self.assertFalse(recorder.confirmed_defeat)

    def test_human_annotation_is_separate_and_cannot_overwrite(self):
        recorder = self.recorder()
        recorder.observe(observation(), 1)
        recorder.finish('game_exited')
        before = (recorder.directory / 'summary.json').read_bytes()
        outcomes.annotate(recorder.directory, 'confirmed_defeat', 'I watched the last city fall.')
        self.assertEqual((recorder.directory / 'summary.json').read_bytes(), before)
        runs, _ = evaluate.load_runs(self.root)
        self.assertEqual(runs[0]['outcome']['outcome'], 'confirmed_defeat')
        with self.assertRaises(ValueError):
            outcomes.annotate(recorder.directory, 'confirmed_victory', 'Changed my mind')

    def test_memory_build_excludes_eval_and_technical_failures(self):
        good = self.completed_run()
        self.completed_run(split='eval')
        bad = self.recorder()
        bad.observe(observation(), 1)
        self.decision(bad)
        bad.observe(observation(), 3)
        bad.finish('diplomacy_unknown')
        artifact = memory.build(self.root, self.root / 'memory.json')
        self.assertEqual(len(artifact['entries']), 1)
        self.assertEqual(artifact['source_runs'], [good.run_id])
        self.assertEqual(artifact['entries'][0]['action'], 'Phalanx')
        self.assertEqual(artifact['entries'][0]['episode_outcome'], 'survived_horizon')
        self.assertEqual(artifact['entries'][0]['attribution'], 'observational_not_causal')

    def memory(self):
        self.completed_run()
        path = self.root / 'memory.json'
        memory.build(self.root, path)
        return memory.ProductionMemory(path)

    def test_retrieval_filters_options_difficulty_government_and_current_run(self):
        store = self.memory()
        e = store.entries[0]
        query = e['features']
        self.assertEqual(len(store.retrieve(query, ['Phalanx'], difficulty='prince')), 1)
        self.assertEqual(store.retrieve(query, ['Temple'], difficulty='prince'), [])
        self.assertEqual(store.retrieve(query, ['Phalanx'], difficulty='king'), [])
        self.assertEqual(store.retrieve(query, ['Phalanx'], difficulty='prince', exclude_run=e['run_id']), [])
        self.assertEqual(store.retrieve({**query,'government':'Monarchy'}, ['Phalanx'], difficulty='prince'), [])
        self.assertIn('not causal rewards', store.prompt([e]))

    def test_memory_rejects_eval_entries_and_has_stable_digest(self):
        store = self.memory()
        self.assertEqual(store.digest, memory.ProductionMemory(store.path).digest)
        data = json.loads(store.path.read_text())
        data['entries'][0]['provenance']['split'] = 'eval'
        store.path.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            memory.ProductionMemory(store.path)

    def test_memory_reaches_model_prompt_and_preserves_safety_override(self):
        from civbot import Bot
        store = self.memory()
        bot = Bot.__new__(Bot)
        bot.production_memory = store
        bot.difficulty = 'prince'
        bot.brain = SimpleNamespace(ask=Mock(return_value=('Settlers','expand','model')),
                                    last_result={'raw_choice':'Settlers'})
        bot.strategist = SimpleNamespace(text=lambda: 'expand')
        info = dict(size=2, defenders=0, modern=0, supported=0, cap=3, capital=True)
        own = observation()
        own['cities'][0]['name'] = 'Rome'
        with patch('civbot.brain.describe_empire', return_value='state'), \
                patch('civbot.experiments.observe_empire', return_value=own):
            pick = bot.brain_production(object(), 1, 'Rome', {}, ['Phalanx','Settlers'], info, 'Phalanx')
        self.assertEqual(pick, 'Phalanx')
        self.assertIn('Historical production experiences', bot.brain.ask.call_args.args[1])
        self.assertEqual(bot.production_trace['memory']['sha256'], store.digest)
        self.assertTrue(bot.production_trace['memory']['example_ids'])
        self.assertEqual(bot.production_trace['override'], 'empty_city_needs_defender')
