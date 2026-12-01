import json
from pathlib import Path
import tempfile
import unittest
from reliability import Trace
from reliability_benchmark import score, prepare, FROZEN_ENV
import paired_comparison as paired
from experiments import EpisodeRecorder


class ReliabilityTests(unittest.TestCase):
    def test_prepare_freezes_standard_pairs_and_rejects_tampering(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            starts = []
            for index in range(4):
                save = root / f'start{index}.SVE'
                save.write_bytes(bytes([index])*37856)
                save.with_suffix('.MAP').write_bytes(bytes([index])*80)
                starts.append(dict(save=str(save), native_turn=1, cities=0,
                    save_sha256=paired.digest(save), map_sha256=paired.digest(save.with_suffix('.MAP'))))
            receipt = root/'receipt.json'
            receipt.write_text(json.dumps(dict(starts=starts)))
            plan = prepare(root/'prepared', receipt)
            self.assertEqual(len(plan['jobs']), 8)
            self.assertEqual(plan['reliability_environment'], FROZEN_ENV)
            self.assertTrue(all(j['profile']=='standard' and j['variant']=='aggressive_tribal_villages' for j in plan['jobs']))
            Path(starts[0]['save']).write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'receipt mismatch'):
                prepare(root/'tampered', receipt)
            self.assertFalse((root/'tampered').exists())

    def test_first_divergence_survives_later_symptom(self):
        trace = Trace()
        events = [('game_clock', {'native_turn': 7}), ('input_intent', {}),
                  ('ui_wait_result', {'changed': False}), ('input_retry_stalled', {})]
        for i, (kind, payload) in enumerate(events):
            result = trace.observe(dict(sequence=i, type=kind, **payload))
        self.assertEqual(result['earliest_turn_anomaly']['sequence'], 2)
        self.assertEqual(result['preceding_input_sequence'], 1)
        result = trace.observe(dict(sequence=4,type='game_clock',native_turn=8))
        self.assertIsNone(result['earliest_turn_anomaly'])
        self.assertEqual(trace.summary()['earliest_observed_anomaly']['sequence'],2)

    def test_screen_change_is_not_verified_action(self):
        trace = Trace()
        trace.observe(dict(sequence=0,type='ui_wait_result',changed=True))
        self.assertEqual(trace.summary()['counts'], {})

    def test_recorder_persists_diagnostic(self):
        with tempfile.TemporaryDirectory() as temp:
            recorder = EpisodeRecorder(temp, {})
            recorder.event('input_intent', key='b')
            recorder.event('ui_wait_result', changed=False)
            recorder.finish('enter_stalled')
            summary = json.loads((recorder.directory/'summary.json').read_text())
            self.assertEqual(summary['reliability']['earliest_observed_anomaly']['type'],'ui_wait_result')

    def test_horizon_alone_cannot_pass(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            (root/'summary.json').write_text(json.dumps(dict(reason='turn_limit',wall_seconds=10,
                final_observation_at_boundary=True)))
            events=[dict(sequence=0,type='comparison_start_verified')]
            for t in range(101):
                events.append(dict(sequence=len(events),type='game_clock',native_turn=t+1,elapsed_turns=t,skipped_native_turns=0))
                events.append(dict(sequence=len(events),type='observation',observation=dict(clock=dict(elapsed_turns=t),metrics=dict(gold=0,population=0,cities=0,techs=0))))
            def write():
                (root/'events.jsonl').write_text('\n'.join(map(json.dumps,events)))
            write()
            self.assertTrue(score(root)['accepted'])
            events.append(dict(sequence=2,type='focus_pause'))
            write()
            self.assertFalse(score(root)['accepted'])
            events.pop();events[-2]['skipped_native_turns']=1;write()
            self.assertFalse(score(root)['accepted'])


if __name__ == '__main__':
    unittest.main()
