from types import SimpleNamespace
from unittest.mock import patch
import json

import benchmark_model
import production_memory
from test_experiments import RecorderFixture, observation


class BenchmarkTests(RecorderFixture):
    def cases(self, count=7):
        recorder = self.recorder()
        for i in range(count):
            recorder.decision(observation=observation(), turn=i+1, city='City0',
                options=['Phalanx','Settlers'], selected_action='Phalanx',
                trace={'prompt_state': f'saved state {i}\n\nHistorical production experiences old context',
                       'rules_pick':'Phalanx'})
        return recorder

    def test_sample_spans_saved_cases_and_removes_old_memory(self):
        self.cases()
        cases = benchmark_model.saved_cases(self.root, 3)
        self.assertEqual([r['decision_id'] for r in cases], ['d1','d4','d7'])
        self.assertEqual([r['state'] for r in cases], ['saved state 0','saved state 3','saved state 6'])

    def test_comparison_injects_memory_only_in_its_arm_and_saves_results(self):
        self.completed_run()
        path = self.root / 'memory.json'
        production_memory.build(self.root, path)
        self.cases(2)
        prompts = []
        class FakeBrain:
            def __init__(self, *a, **kw):
                self.last_result = None
            def ask(self, kind, state, options, fallback):
                prompts.append(state)
                self.last_result = dict(source='model',choice='Phalanx',seconds=1,
                                        rules_pick=fallback)
        args = SimpleNamespace(output=self.root/'bench', episodes=self.root,
            samples=2, memory=path, model='fake', cpu=True, timeout=20)
        with patch('benchmark_model.brain.Brain', FakeBrain), \
                patch('benchmark_model.brain.model_identity', return_value={'name':'fake'}):
            benchmark_model.run(args)
        data = json.loads((args.output/'results.json').read_text())
        self.assertEqual(len(data['results']), 4)
        self.assertEqual(sum('Historical production experiences' in p for p in prompts), 2)
        self.assertEqual(len(prompts), 5)  # separate warm-up plus four actual requests
        self.assertTrue((args.output/'REPORT.md').exists())
