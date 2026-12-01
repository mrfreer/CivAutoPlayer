import json
from pathlib import Path
from types import SimpleNamespace
import unittest
import uuid
from unittest.mock import Mock, patch

import batch


class BatchTests(unittest.TestCase):
    def test_cli_zero_turns_disables_horizon_and_negative_is_rejected(self):
        command = ['batch.py', '--output', str(self.root), '--turns', '0',
                   '--bot', __file__, '--dosbox', __file__,
                   '--base-config', __file__, '--game-dir', str(self.root)]
        with patch('sys.argv', command), patch('batch.run_batch') as run:
            batch.main()
        self.assertEqual(run.call_args.args[0].turns, 0)
        command[4] = '-1'
        with patch('sys.argv', command), patch('sys.stderr'), self.assertRaises(SystemExit) as raised:
            batch.main()
        self.assertEqual(raised.exception.code, 2)

    def test_long_mode_continues_after_failures_within_attempt_cap(self):
        self.args.continue_on_failure = True
        self.args.failure_cooldown = 0
        self.args.failure_limit = 1
        self.args.games, self.args.max_attempts = 2, 4
        def attempt(args, folder, index):
            return self.attempt('technical_failure' if index % 2 else 'horizon')(args, folder, index)
        state = batch.run_batch(self.args, attempt)
        self.assertEqual(state['phase'], 'complete')
        self.assertEqual(state['completed_trials'], 2)
        self.assertEqual(len(state['attempts']), 4)
        self.assertTrue((self.root / 'PROGRESS.md').exists())

    def test_stop_during_failure_cooldown_prevents_next_launch(self):
        self.args.continue_on_failure = True
        self.args.failure_cooldown = 60
        with patch('batch.time.sleep', side_effect=lambda seconds: self.args.stop.touch()):
            state = batch.run_batch(self.args, self.attempt('technical_failure'))
        self.assertEqual(state['phase'], 'stopped')
        self.assertEqual(len(state['attempts']), 1)

    def test_total_time_limit_prevents_another_attempt_on_resume(self):
        self.args.games = 1
        state = batch.run_batch(self.args, self.attempt('horizon'))
        state['started_at'] = 0
        batch.save(self.root / 'batch.json', state)
        self.args.games = 2
        self.args.max_hours = 1
        self.assertEqual(batch.run_batch(self.args, self.attempt('horizon'))['phase'], 'time_limit')

    def setUp(self):
        self.root = Path('build/test-temp') / ('batch_' + uuid.uuid4().hex)
        self.root.mkdir(parents=True)
        self.args = SimpleNamespace(output=self.root, stop=self.root / 'STOP', games=5,
            turns=20, max_attempts=15, failure_limit=3, stall_seconds=600,
            max_seconds=10800, bot='bot.exe', dosbox='dosbox.exe', base_config='base',
            game_dir='game', difficulty='prince', brain=None, brain_cpu=False,
            split='train', seed=100)
        self.addCleanup(self.cleanup)

    def cleanup(self):
        import shutil
        shutil.rmtree(self.root)

    def attempt(self, outcome):
        def run(args, folder, index):
            folder.mkdir()
            result = dict(attempt=index, directory=str(folder), outcome=outcome,
                          reason=outcome, completed_turns=20)
            batch.save(folder / 'result.json', result)
            return result
        return run

    def test_five_trials_and_resume_does_not_repeat(self):
        state = batch.run_batch(self.args, self.attempt('horizon'))
        self.assertEqual(state['completed_trials'], 5)
        def never(*args):
            self.fail('Completed batch must not run another attempt')
        self.assertEqual(batch.run_batch(self.args, never)['phase'], 'complete')

    def test_repeated_failure_trips_breaker_and_does_not_count_games(self):
        state = batch.run_batch(self.args, self.attempt('technical_failure'))
        self.assertEqual(state['phase'], 'needs_attention')
        self.assertEqual(state['completed_trials'], 0)
        self.assertEqual(len(state['attempts']), 3)

    def test_failure_then_success_keeps_distinct_counts(self):
        self.args.games = 1
        def attempt(args, folder, index):
            return self.attempt('technical_failure' if index == 1 else 'defeat')(args, folder, index)
        state = batch.run_batch(self.args, attempt)
        self.assertEqual(state['completed_trials'], 1)
        self.assertEqual(len(state['attempts']), 2)

    def test_stop_file_prevents_launch(self):
        self.args.stop.touch()
        self.assertEqual(batch.run_batch(self.args)['phase'], 'stopped')

    def test_changed_experiment_rejected(self):
        batch.run_batch(self.args, self.attempt('horizon'))
        self.args.turns = 100
        with self.assertRaises(ValueError):
            batch.run_batch(self.args, self.attempt('horizon'))

    def test_interrupted_attempt_not_overwritten(self):
        folder = self.root / 'attempt-0001'
        folder.mkdir()
        self.args.games = 1
        state = batch.run_batch(self.args, self.attempt('horizon'))
        self.assertEqual([r['attempt'] for r in state['attempts']], [1, 2])
        self.assertEqual(state['attempts'][0]['reason'], 'supervisor_interrupted')

    def test_horizon_is_truncation_and_failure_is_not_defeat(self):
        self.assertEqual(batch.classify({'reason': 'turn_limit', 'completed_turns': 20}), 'horizon')
        self.assertEqual(batch.classify({'reason': 'defeat', 'terminated': True,
            'outcome': {'outcome':'confirmed_defeat'}}), 'defeat')
        self.assertEqual(batch.classify({'reason': 'defeat', 'terminated': True}), 'technical_failure')
        self.assertEqual(batch.classify({'reason': 'game_exited'}), 'technical_failure')
        self.assertEqual(batch.classify({'reason': 'defeat', 'terminated': True}, 'watchdog_stall'), 'technical_failure')

    def test_pause_and_turn_progress_reset_stall_timer(self):
        reason, progress, turn = batch.watchdog(
            {'phase':'paused', 'time':999, 'turns':4}, 1000, 0, 0, 4, 600, 10800)
        self.assertIsNone(reason)
        self.assertEqual(progress, 1000)
        self.assertEqual(batch.watchdog({}, 1000, 0, 0, 0, 600, 10800)[0], 'watchdog_stall')
        self.assertEqual(batch.watchdog({'turns':5}, 1000, 0, 0, 4, 600, 10800), (None,1000,5))

    def test_wall_limit_still_bounds_pause(self):
        self.assertEqual(batch.watchdog({'phase':'paused', 'time':11000},
            11000, 0, 10990, 0, 600, 10800)[0], 'wall_limit')

    def test_report_finds_nested_batch_episodes(self):
        import evaluate
        folder = self.root / 'attempt-0001/episodes/run1'
        folder.mkdir(parents=True)
        record = {'schema_version': 1, 'run_id': 'run1'}
        batch.save(folder / 'metadata.json', record)
        batch.save(folder / 'summary.json', record)
        runs, warnings = evaluate.load_runs(self.root)
        self.assertEqual(len(runs), 1)
        self.assertEqual(warnings, [])

    def test_input_rejects_another_dosbox_window(self):
        import winio
        native = Mock()
        native.GetForegroundWindow.return_value = 8
        with patch.object(winio, 'user32', native), patch.object(winio, 'TARGET_HWND', 7):
            self.assertFalse(winio._dosbox_in_front())
            with self.assertRaises(winio.NotFocused):
                winio.key('enter')
            with self.assertRaises(winio.NotFocused):
                winio.click(7, 100, 100)
        native.SendInput.assert_not_called()
        native.SetCursorPos.assert_not_called()

    def test_attempt_owns_processes_and_records_fresh_episode(self):
        import winio
        self.args.base_config = self.root / 'base.conf'
        self.args.base_config.write_text('[sdl]\nfullscreen=false\n[autoexec]\nold-mount\n')
        self.args.game_dir = self.root / 'game'
        folder = self.root / 'attempt-0001'
        game, bot = Mock(), Mock()
        game.pid = 123
        game.poll.return_value = None
        bot.poll.return_value = 0
        def popen(command, **kw):
            if len(command) > 3:
                episode = folder / 'episodes/run1'
                episode.mkdir(parents=True)
                batch.save(episode / 'summary.json',
                           {'reason': 'turn_limit', 'completed_turns': 20})
                self.assertIn('123', command)
                self.assertIn('--new-game', command)
                if self.args.turns == 0:
                    self.assertNotIn('--turns', command)
                else:
                    self.assertEqual(command[command.index('--turns') + 1], str(self.args.turns))
                return bot
            return game
        with patch('batch.subprocess.Popen', side_effect=popen), \
                patch.object(winio, 'find_dosbox', return_value=7):
            result = batch.run_attempt(self.args, folder, 1)
        self.assertEqual(result['outcome'], 'horizon')
        game.terminate.assert_called_once()
        bot.terminate.assert_not_called()
        config = (folder / 'dosbox.conf').read_text()
        self.assertNotIn('old-mount', config)
        self.assertEqual(config.count('mount c'), 1)

    def test_unlimited_attempt_omits_packaged_bot_turn_limit_argument(self):
        self.args.turns = 0
        self.test_attempt_owns_processes_and_records_fresh_episode()
