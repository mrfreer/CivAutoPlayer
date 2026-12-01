"""Completion requires recorded, verified horizons, not a zero exit status."""
import json
from pathlib import Path
import tempfile
import unittest
from tools.run_attack_operation_probe import completion_status


class OperationProbeTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(dir='build');self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.write('plan.json',dict(turns=20,jobs=[dict(job_id='A'),dict(job_id='B')]))
        self.write('comparison-report.json',dict(complete=True,all_starts_matched=True))
        for job in ('A','B'):
            self.write(f'jobs/{job}/result.json',dict(outcome='horizon',reason='turn_limit',
                completed_turns=20,summary=dict(horizon_exact=True)))

    def write(self,path,data):
        path=self.root/path;path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(data))

    def test_verified_exact_replays_finish(self):
        status=completion_status(self.root,0)
        self.assertEqual(status['phase'],'finished')
        self.assertEqual(status['games_at_horizon'],2)

    def test_zero_exit_after_timeout_and_unstarted_job_needs_attention(self):
        self.write('jobs/A/result.json',dict(outcome='technical_failure',reason='wall_limit',completed_turns=15))
        (self.root/'jobs/B/result.json').unlink()
        self.write('comparison-report.json',dict(complete=False,all_starts_matched=False))
        status=completion_status(self.root,0)
        self.assertEqual(status['phase'],'needs_attention')
        self.assertEqual((status['games'],status['games_recorded'],status['games_at_horizon']),(2,1,0))
        self.assertEqual(status['job_results'][0]['reason'],'wall_limit')
        self.assertEqual(status['job_results'][1]['outcome'],'pending')

    def test_missing_report_or_unverified_starts_cannot_finish(self):
        for report in ({},dict(complete=True,all_starts_matched=False)):
            self.write('comparison-report.json',report)
            self.assertEqual(completion_status(self.root,0)['phase'],'needs_attention')
        (self.root/'comparison-report.json').unlink()
        self.assertEqual(completion_status(self.root,0)['phase'],'needs_attention')

    def test_truncated_overshot_or_unverified_horizon_cannot_finish(self):
        for outcome,turns,exact in [('defeat',10,False),('horizon',21,False),('horizon',20,None)]:
            self.write('jobs/B/result.json',dict(outcome=outcome,completed_turns=turns,
                summary=dict(horizon_exact=exact)))
            self.assertEqual(completion_status(self.root,0)['phase'],'needs_attention')

    def test_process_failure_still_needs_attention(self):
        self.assertEqual(completion_status(self.root,1)['phase'],'needs_attention')

    def test_empty_plan_cannot_finish(self):
        self.write('plan.json',dict(turns=20,jobs=[]))
        self.assertIn('no_planned_jobs',completion_status(self.root,0)['completion_issues'])
