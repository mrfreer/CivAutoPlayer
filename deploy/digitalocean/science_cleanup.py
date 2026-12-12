"""Reclaim duplicate game assets from old demo attempts; preserve all evidence.

Dry-run by default. Only byte-identical copies of canonical package files are
eligible. Saved games, maps, mutable data, results, logs and screenshots remain.
Run as civwine, never root. Unknown active-run state fails closed.
"""
import argparse
import hashlib
import json
import re
import time
from pathlib import Path

BASE = Path('/var/lib/civwine')
SESSION = re.compile(r'\d{8}T\d{6}Z')
PRESERVE = {'.sve', '.map', '.dta'}


def digest(path):
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(block)
    return result.digest()


def cleanup(base=BASE, *, apply=False, now=None):
    now = time.time() if now is None else now
    base = Path(base).resolve()
    root = base / 'science-sessions'
    source = base / 'CivAutoPlayer' / 'game'
    result = {'apply': apply, 'eligible_files': 0, 'eligible_bytes': 0,
              'removed_files': 0, 'reclaimed_bytes': 0}
    if root.is_symlink() or source.is_symlink() or not root.is_dir() or not source.is_dir():
        return {**result, 'skipped': 'missing or linked game directories'}
    if source.resolve() != source:
        return {**result, 'skipped': 'linked canonical package'}
    report_path = base / 'report.json'
    try:
        if report_path.is_symlink() or report_path.stat().st_size > 262144:
            raise ValueError('invalid report')
        report = json.loads(report_path.read_text())
        output = report.get('output')
        if output:
            active = Path(output)
            if active.is_symlink() or active.resolve().parent != root or not SESSION.fullmatch(active.name):
                raise ValueError('unexpected active session')
            active = active.resolve()
        elif report.get('progress', {}).get('phase') == 'paused: low disk space':
            active = None
        else:
            raise ValueError('unknown active session')
    except (OSError, ValueError, TypeError, AttributeError):
        return {**result, 'skipped': 'unknown active session'}

    sessions = sorted((p for p in root.iterdir() if SESSION.fullmatch(p.name)
                       and p.is_dir() and not p.is_symlink()), reverse=True)
    # Keep two newest attempts intact even across report updates/startup races.
    protected = set(sessions[:2])
    canonical = {}
    for session in sessions:
        if session in protected or session == active or now - session.stat().st_mtime < 3600:
            continue
        for run in session.glob('vision-pilot-*'):
            if run.is_symlink() or not run.is_dir():
                continue
            game = run / 'game'
            if game.is_symlink() or not game.is_dir() or not game.resolve().is_relative_to(root):
                continue
            # Original game assets are flat. Never traverse subdirectories/links.
            for copied in game.iterdir():
                original = source / copied.name
                if (copied.suffix.lower() in PRESERVE or copied.is_symlink()
                        or not copied.is_file() or original.is_symlink() or not original.is_file()):
                    continue
                size = copied.stat().st_size
                if size != original.stat().st_size:
                    continue
                if original not in canonical:
                    canonical[original] = digest(original)
                if digest(copied) != canonical[original]:
                    continue
                result['eligible_files'] += 1
                result['eligible_bytes'] += size
                if apply:
                    copied.unlink()
                    result['removed_files'] += 1
                    result['reclaimed_bytes'] += size
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    print(json.dumps(cleanup(apply=args.apply)), flush=True)
