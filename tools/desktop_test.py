"""Offline desktop endurance test and permanent human-readable run reports."""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import subprocess
import sys
import traceback

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / 'test-reports'


def read(path):
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}


def report(session, folder, error=None):
    # Older baseline receipts predate this field and always used Prince.
    difficulty = session.get('difficulty', 'prince' if session.get('output') else 'unknown').title()
    lines = ['CIV BOT TEST REPORT', '',
             f"Latest source snapshot; {session.get('profile', 'standard').title()} / {difficulty} / "
             f"{', '.join(session.get('civilizations', ['Greeks']))}; no AI service used.",
             'A limit or technical stop is not a completed game or a victory.',
             f"Game files: {session.get('output', 'No game started')}",
             f"Session phase: {session.get('phase', 'startup failed')}"]
    if error or session.get('error'):
        lines += ['', 'SUPERVISOR ERROR', str(error or session['error'])]
    productivity = Counter()
    for result in session.get('results', []):
        summary = result.get('summary') or {}
        lines += ['', f"Outcome: {result.get('outcome', 'unknown')}",
                  f"Stop reason: {result.get('reason', 'unknown')}",
                  f"Elapsed native turns: {result.get('completed_turns', 'unknown')}",
                  f"Wall seconds: {result.get('seconds', 'unknown')}",
                  f"Peak cities: {summary.get('max_cities', 'unknown')}",
                  f"Final observation at stop boundary: {summary.get('final_observation_at_boundary', 'unknown')}",
                  '', 'LAST OBSERVED PERFORMANCE (may precede the stop)']
        initial, final = summary.get('initial') or {}, summary.get('final') or {}
        for key in ('cities', 'population', 'techs', 'units', 'gold', 'disorder_cities'):
            lines.append(f"{key}: {initial.get(key, 'unknown')} -> {final.get(key, 'unknown')}")
        lines += ['', 'RECORDED EVENT COUNTS', json.dumps(summary.get('counts', {}), indent=2)]
        attempt = Path(result['directory'])
        for path in sorted((attempt / 'episodes').glob('*/events.jsonl')):
            with path.open(encoding='utf-8') as stream:
                for raw in stream:
                    try:
                        event = json.loads(raw)
                    except json.JSONDecodeError:
                        continue  # Abruptly terminated last line; raw file is retained.
                    if event.get('type') == 'city_productivity':
                        for finding in event.get('findings', []):
                            productivity[(event.get('city', '?'), finding)] += 1
        for name in ('bot-error.log', 'runner-error.txt'):
            path = attempt / name
            if path.exists() and path.stat().st_size:
                lines += ['', f'ERROR LOG: {path}', path.read_text(encoding='utf-8', errors='replace')[-16000:]]
    lines += ['', 'CITY PRODUCTIVITY: observed city-turn counts, not independent failures']
    lines += [f'{city}: {finding} = {count}' for (city, finding), count in sorted(productivity.items())]
    if not productivity:
        lines.append('No productivity findings recorded; coverage may be absent.')
    lines += ['', 'Full logs, screenshots, events and source hashes remain in the game folder.',
              'These fresh games are exploratory tests, not matched strategy comparisons.']
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'session.json').write_text(json.dumps(session, indent=2), encoding='utf-8')
    target = folder / 'REPORT.txt'
    target.write_text('\n'.join(lines), encoding='utf-8')
    return target


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--report-session', type=Path, help='Report an existing session without playing')
    args = parser.parse_args()
    REPORTS.mkdir(exist_ok=True)
    folder = REPORTS / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder.mkdir()
    pointer = ROOT / 'build/baseline-session.json'
    previous = read(pointer).get('output')
    error, session = None, {}
    if args.report_session:
        session = read(args.report_session)
    else:
        print('Testing current source on Warlord. Up to 1000 turns / 8 hours, or game end / error.', flush=True)
        print('Use the Stop Civ Test desktop shortcut to stop and retain results.', flush=True)
        print(f'Logs and final report: {folder}', flush=True)
        try:
            with (folder / 'supervisor.log').open('w', encoding='utf-8') as log:
                result = subprocess.run([
                    sys.executable, str(ROOT / 'tools/run_fresh_hut_games.py'),
                    '--turns', '1000', '--max-seconds', '28800', '--difficulty', 'warlord', '--hut-screen-audit'
                ], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
            if result.returncode:
                error = f'Supervisor exited {result.returncode}; see supervisor.log in this report folder.'
        except BaseException:
            error = traceback.format_exc()
        current = read(pointer)
        if current.get('output') != previous:
            session = current
    target = report(session, folder, error)
    (REPORTS / 'LATEST.txt').write_text(str(target), encoding='utf-8')
    print(f'Report saved: {target}', flush=True)
    if not args.report_session:
        subprocess.Popen(['notepad.exe', str(target)])


if __name__ == '__main__':
    main()
