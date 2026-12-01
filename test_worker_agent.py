import unittest
import worker_agent
from pathlib import Path
import tempfile
import json
from unittest.mock import Mock,patch


class WorkerPlanTests(unittest.TestCase):
    def test_comparison_shortcut_can_select_science_candidate(self):
        with patch('sys.argv',['worker','--comparison','--choose-comparison']),patch('builtins.input',side_effect=['balanced','science']),patch('worker_agent.run') as run:
            worker_agent.main()
        self.assertTrue(run.call_args.args[4])
        self.assertEqual(run.call_args.args[-2:],('balanced','science'))
    def test_packaged_comparison_uses_enrollment_uploads_and_one_sequential_runner(self):
        with tempfile.TemporaryDirectory(dir='build') as temporary:
            root=Path(temporary);(root/'data').mkdir()
            (root/'data/worker-credential.json').write_text(json.dumps(dict(role='worker',worker_id='test-pc',token='test')))
            for i in range(3):
                folder=root/'comparison-starts'/str(i);folder.mkdir(parents=True)
                (folder/'CIVIL0.SVE').write_bytes(bytes([i])*37856);(folder/'CIVIL0.MAP').write_bytes(bytes([i])*100)
            child=Mock();child.poll.return_value=0
            with patch('worker_agent.check'),patch('worker_agent.spawn',return_value=child) as spawn,patch('telemetry_uploader.post'),patch('batch.set_awake'):
                worker_agent.run(root,'balanced',1,12,comparison=True)
            commands=[call.args[0] for call in spawn.call_args_list]
            self.assertEqual(len(commands),3)
            self.assertIn('--internal-paired',commands[0]);self.assertIn('--background-window',commands[0])
            self.assertIn('--internal-upload',commands[1]);self.assertIn('--internal-upload',commands[2])
            self.assertIn('--glyph-template',commands[0])
            self.assertEqual(len(list((root/'data/comparisons').glob('*/plan.json'))),1)
    def test_stop_covers_comparison_and_ordinary_jobs_only_in_this_folder(self):
        with tempfile.TemporaryDirectory(dir='build') as temporary:
            root=Path(temporary)
            ordinary=root/'data/batches/session/worker-1/trials';ordinary.mkdir(parents=True)
            paired=root/'data/comparisons/session';paired.mkdir(parents=True)
            unrelated=root/'other';unrelated.mkdir()
            worker_agent.stop_all(root)
            self.assertTrue((ordinary/'STOP').exists());self.assertTrue((paired/'STOP').exists())
            self.assertFalse((unrelated/'STOP').exists())
    def test_mixed_is_balanced_and_bounded(self):
        planned=worker_agent.plan('mixed',12)
        self.assertEqual({p:planned.count(p) for p in worker_agent.PROFILES},
                         {'army-aggressive':3,'builder':3,'balanced':3,'science':3,'surprise-attack':0})
        for count in (0,1,3,13):
            with self.assertRaises(ValueError):worker_agent.plan('mixed',count)

    def test_single_strategy_remains_explicit(self):
        self.assertEqual(worker_agent.plan('builder',2),['builder','builder'])
        for profile in ('unknown','standard'):
            with self.assertRaises(ValueError):worker_agent.plan(profile,1)

    def test_nonfinite_deadlines_rejected(self):
        self.assertEqual(worker_agent.hours_valid(float('nan')),0)
        self.assertEqual(worker_agent.hours_valid(float('inf')),0)
        self.assertEqual(worker_agent.hours_valid(12),12)
