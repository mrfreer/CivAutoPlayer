"""Deployment CLI tests; never start DOSBox or access the live server."""
from pathlib import Path
from unittest.mock import patch

from civ_eval import pilot
import importlib.util


spec = importlib.util.spec_from_file_location('science_runner',
    Path(__file__).resolve().parents[1] / 'deploy/digitalocean/science_runner.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


def test_explicit_server_paths_and_foreground_reach_runner():
    argv = ['pilot', '--package-dir', 'package', '--output-dir', 'results',
            '--status-file', 'progress.json', '--stop-file', 'STOP', '--foreground',
            '--turns', '1000', '--max-seconds', '43200']
    with patch('sys.argv', argv), patch.object(pilot, 'run_pilot', return_value={}) as run:
        pilot.main()
    args = run.call_args.kwargs
    assert args['package_dir'] == Path('package')
    assert args['output_dir'] == Path('results')
    assert args['status_file'] == Path('progress.json')
    assert args['stop_file'] == Path('STOP')
    assert args['background'] is False
    assert args['turns'] == 1000


def test_bundle_check_does_not_start_a_game():
    with patch('sys.argv', ['pilot', '--check']), patch.object(pilot, 'run_pilot') as run:
        pilot.main()
    run.assert_not_called()


def test_foreground_inputs_use_existing_focus_api():
    with patch.object(pilot.winio, 'BACKGROUND', False), \
         patch.object(pilot.winio, 'ready', return_value=False), \
         patch.object(pilot.winio, 'focus', return_value=True) as focus, \
         patch.object(pilot.winio, 'key') as key, \
         patch.object(pilot.winio, 'click') as click, patch.object(pilot.time, 'sleep'):
        pilot._safe_send_key(123, 'enter')
        pilot._safe_send_click(123, 100, 120)
    assert focus.call_count == 2
    key.assert_called_once_with('enter', mods=())
    click.assert_called_once_with(123, 100, 120)


def test_low_disk_pauses_without_launching_a_game(tmp_path):
    with patch.object(runner, 'BASE', tmp_path), patch.object(runner.signal, 'signal'), \
         patch.object(runner.shutil, 'disk_usage') as disk, \
         patch.object(runner.subprocess, 'Popen') as launch, \
         patch.object(runner.time, 'sleep', side_effect=lambda _: (tmp_path / 'STOP').touch()):
        disk.return_value.free = 100 * 1024 * 1024
        runner.main()
    launch.assert_not_called()
    assert 'low disk space' in (tmp_path / 'report.json').read_text()


def test_dashboard_stop_reaches_current_game(tmp_path):
    class Game:
        def poll(self):
            return 0 if list((tmp_path / 'science-sessions').glob('*/STOP')) else None

    with patch.object(runner, 'BASE', tmp_path), patch.object(runner.signal, 'signal'), \
         patch.object(runner.shutil, 'disk_usage') as disk, \
         patch.object(runner.subprocess, 'Popen', return_value=Game()) as launch, \
         patch.object(runner.time, 'sleep', side_effect=lambda _: (tmp_path / 'STOP').touch()):
        disk.return_value.free = 1024 * 1024 * 1024
        runner.main()
    assert len(list((tmp_path / 'science-sessions').glob('*/STOP'))) == 1
    command = launch.call_args.args[0]
    assert '--stop-file' in command
    assert '--foreground' in command
