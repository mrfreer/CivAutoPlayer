import importlib.util
import json
import os
from pathlib import Path

spec = importlib.util.spec_from_file_location('science_cleanup',
    Path(__file__).resolve().parents[1] / 'deploy/digitalocean/science_cleanup.py')
cleanup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cleanup)


def setup_runs(base):
    source = base / 'CivAutoPlayer' / 'game'
    source.mkdir(parents=True)
    for name, data in [('CIV.EXE', b'original'), ('ARCH.PIC', b'art'),
                       ('CIVIL0.SVE', b'save'), ('CIVIL0.MAP', b'map'), ('FAME.DTA', b'fame')]:
        (source / name).write_bytes(data)
    runs = []
    for n in range(1, 5):
        session = base / 'science-sessions' / f'2026010{n}T000000Z'
        game = session / 'vision-pilot-example' / 'game'
        game.mkdir(parents=True)
        for asset in source.iterdir():
            (game / asset.name).write_bytes(asset.read_bytes())
        (session / 'result.json').write_text('{}')
        (session / 'worker.log').write_text('evidence')
        (game.parent / 'last_screen.png').write_bytes(b'screenshot')
        os.utime(session, (1, 1))
        runs.append(session)
    (base / 'report.json').write_text(json.dumps({'output': str(runs[0])}))
    return runs


def test_only_verified_duplicates_in_old_inactive_runs_are_removed(tmp_path):
    runs = setup_runs(tmp_path)
    game = runs[1] / 'vision-pilot-example' / 'game'
    (game / 'ARCH.PIC').write_bytes(b'new')  # Same length, different checksum.
    (game / 'new-file.txt').write_text('unique')
    result = cleanup.cleanup(tmp_path, apply=True, now=10000)
    assert result['removed_files'] == 1
    assert result['reclaimed_bytes'] == len(b'original')
    assert not (game / 'CIV.EXE').exists()
    for name in ('ARCH.PIC', 'CIVIL0.SVE', 'CIVIL0.MAP', 'FAME.DTA', 'new-file.txt'):
        assert (game / name).exists()
    for run in (runs[0], runs[2], runs[3]):
        assert (run / 'vision-pilot-example/game/CIV.EXE').exists()
    assert (runs[1] / 'result.json').exists()
    assert (runs[1] / 'worker.log').exists()
    assert (game.parent / 'last_screen.png').exists()


def test_dry_run_and_unknown_state_never_delete(tmp_path):
    runs = setup_runs(tmp_path)
    result = cleanup.cleanup(tmp_path, now=10000)
    assert result['eligible_files'] == 2
    assert result['removed_files'] == 0
    (tmp_path / 'report.json').write_text('invalid')
    result = cleanup.cleanup(tmp_path, apply=True, now=10000)
    assert result['skipped'] == 'unknown active session'
    assert (runs[1] / 'vision-pilot-example/game/CIV.EXE').exists()


def test_recent_attempts_and_unexpected_output_are_protected(tmp_path):
    runs = setup_runs(tmp_path)
    os.utime(runs[1], (9900, 9900))
    assert cleanup.cleanup(tmp_path, apply=True, now=10000)['removed_files'] == 0
    (tmp_path / 'report.json').write_text(json.dumps({'output': str(tmp_path.parent)}))
    assert cleanup.cleanup(tmp_path, apply=True, now=10000)['skipped'] == 'unknown active session'
