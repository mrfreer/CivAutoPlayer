"""Run the matched fresh-start pilot, then the four pairs if it passes."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import os
from pathlib import Path
import shutil
import sys
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import batch
import marshal
import re
import types
import paired_comparison as paired


def audit(binary, log_name='standard-validation-full-tests.log', extra_modules=()):
    from PyInstaller.archive.readers import CArchiveReader
    archive = CArchiveReader(str(binary))
    pyz = archive.open_embedded_archive(next(n for n in archive.toc if n.startswith('PYZ')))
    fields = ('co_code', 'co_names', 'co_varnames', 'co_argcount', 'co_posonlyargcount',
              'co_kwonlyargcount', 'co_flags', 'co_stacksize', 'co_freevars', 'co_cellvars',
              'co_exceptiontable')
    def same(a, b):
        if isinstance(a, types.CodeType):
            return (isinstance(b, types.CodeType) and all(getattr(a, k) == getattr(b, k) for k in fields)
                    and len(a.co_consts) == len(b.co_consts) and all(same(x, y) for x, y in zip(a.co_consts, b.co_consts)))
        return type(a) == type(b) and a == b
    checks = {}
    base = ('civbot', 'quick_selection', 'unit_registry', 'unit_selection', 'expansion_trial',
            'winio', 'production', 'expansion_policy', 'diplomacy', 'confirmation_guard')
    for name in base + tuple(extra_modules):
        frozen = marshal.loads(archive.extract(name)) if name == 'civbot' else pyz.extract(name)
        checks[name] = same(compile((ROOT / (name + '.py')).read_bytes(), name + '.py', 'exec'), frozen)
    assert all(checks.values()), checks
    log = (ROOT / 'build' / log_name).read_text(encoding='utf-8')
    assert '\nOK\n' in log and 'FAILED (' not in log
    return dict(frozen_source_matches=checks, tests=int(re.search(r'Ran (\d+) tests', log).group(1)))


def observations(folder):
    import json
    rows = {}
    for path in folder.glob('attempt/episodes/*/events.jsonl'):
        with path.open(encoding='utf-8') as events:
            for event in map(json.loads, events):
                if event.get('type') == 'observation' and event.get('periodic', True):
                    state = event['observation']
                    elapsed = state.get('clock', {}).get('elapsed_turns')
                    if elapsed is not None:
                        rows.setdefault(elapsed, state)
    return rows


def score(root, plan):
    rows = []
    for job in plan['jobs']:
        folder = root / 'jobs' / job['job_id']
        path = folder / 'result.json'
        if not path.is_file():
            rows.append(dict(arm=job['replica'], outcome='unrun'))
            continue
        result = paired.read(path)
        obs = observations(folder)
        rows.append(dict(arm=job['replica'], outcome=result['outcome'], reason=result['reason'],
                         turns=result['completed_turns'], seconds=result['seconds'],
                         first_city=next((t for t, s in obs.items() if s['metrics']['cities'] > 0), None),
                         first_tech={tech: next((t for t, s in obs.items() if tech in s.get('techs', [])), None)
                                     for tech in ('Monarchy', 'Gunpowder')},
                         monarchy_adoption=next((t for t, s in obs.items() if s.get('government') == 'Monarchy'), None),
                         checkpoints={str(t): {k: obs[t]['metrics'][k] for k in ('cities', 'population')}
                                      if t in obs else None for t in sorted({50, 100, 150, plan['turns']})}))
    paired.write(root / 'standard-scorecard.json', rows)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capital-growth', action='store_true')
    args = parser.parse_args()
    growth = args.capital_growth
    if batch.free_commit() < 2 * 1024**3 or shutil.disk_usage(ROOT).free < 5 * 1024**3:
        raise RuntimeError('Insufficient resource reserve for validation')
    saves = paired.read(ROOT / 'build/pre-founding-starts-latest.json')['starts']
    if len(saves) != 4 or len({row['map_sha256'] for row in saves}) != 4:
        raise RuntimeError('Four distinct starts required')
    for row in saves:
        save = Path(row['save'])
        if row['native_turn'] not in (0, 1) or row['cities'] or paired.digest(save) != row['save_sha256'] or paired.digest(save.with_suffix('.MAP')) != row['map_sha256']:
            raise RuntimeError('Start does not match its pre-founding receipt')
    build_name = 'capital-growth' if growth else 'standard-validation'
    binary = ROOT / f'dist-{build_name}/Civ Auto Player.exe'
    checks = audit(binary, log_name=f'{build_name}-full-tests.log',
                   extra_modules=('sites', 'campaign', 'campaign_trace', 'navigation', 'movement', 'menus', 'city_viewport'))
    package = Path(paired.read(ROOT / 'build/roster-followthrough-candidate.json')['folder'])
    root = ROOT / 'comparisons' / (build_name + '-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    root.mkdir()
    binaries = {'A': binary if growth else ROOT / 'dist-escort-coordination/Civ Auto Player.exe', 'B': binary}
    flags = ('CIV_ATTACK_ON_ARRIVAL', 'CIV_ESCORT_COORDINATION', 'CIV_PRODUCTION_REFLECTION')
    arms = {}
    for arm, source in binaries.items():
        frozen = root / f'{arm}.exe'
        shutil.copyfile(source, frozen)
        arms[arm] = dict(bot=str(frozen), sha256=paired.digest(frozen),
                         environment={**{flag: str(int(growth or arm == 'B')) for flag in flags},
                                      'CIV_CAPITAL_GROWTH': str(int(growth and arm == 'B')),
                                      'CIV_CAMPAIGN_TRACE': '0', 'OPENBLAS_NUM_THREADS': '1'})
    state = dict(output=str(root), phase='prepared', audit=checks, arms=arms, starts=saves,
                 protocol_exception='Native Save first appears on turn 1. Initial Settlers stayed in place and no city was founded.',
                 baseline='November 2 pre-founding-fix candidate, experimental flags off',
                 candidate='Current combined build, campaign and production flags enabled')
    if growth:
        state.update(baseline='Current candidate with capital growth off',
                     candidate='Same binary and flags with capital growth on')
    latest = ROOT / f'build/{build_name}-latest.json'

    def persist(**updates):
        state.update(updates)
        paired.write(root / 'session.json', state)
        paired.write(latest, state)

    def prepare_pair(name, save, turns, index):
        folder = root / name
        plan = paired.prepare(folder, [Path(save)], turns=turns,
                              profile_a='army-aggressive', profile_b='army-aggressive')
        plan.update(kind='ab_build', build_arms=arms)
        for job in plan['jobs']:
            job['seed'] = 46000 + index
        if index % 2 == 0:
            plan['jobs'].reverse()
        paired.write(folder / 'plan.json', plan)
        (folder / 'TELEMETRY_LOCAL_ONLY').touch()
        return folder, plan

    def run_pair(folder, plan, cap):
        args = SimpleNamespace(output=folder, bot=root / 'B.exe', dosbox=package / 'dosbox/DOSBox.exe',
                               base_config=package / 'dosbox-base.conf', game_dir=package / 'game',
                               glyph_template=package / 'comparison-glyphs.json', background_window=True,
                               max_seconds=cap, stall_seconds=300, defense_model=None)
        report = paired.run(args)
        return dict(report=report, rows=score(folder, plan))

    pilot = prepare_pair('pilot', saves[0]['save'], 10, 1)
    horizon = 225 if growth else 150
    pairs = [prepare_pair(f'map-{i:02d}', row['save'], horizon, i) for i, row in enumerate(saves, 1)]
    active = []
    stopped = False
    batch.set_awake(True)
    try:
        with ThreadPoolExecutor(max_workers=2) as workers:
            def supervise(jobs, cap, name):
                nonlocal stopped
                active[:] = [(folder, workers.submit(run_pair, folder, plan, cap)) for folder, plan in jobs]
                persist(phase=name)
                while any(not future.done() for _, future in active):
                    memory = free_commit()
                    disk = shutil.disk_usage(root).free
                    reason = ('user_stop' if (root / 'STOP').exists() else
                              'low_commit' if memory < 1024**3 else
                              'low_disk' if disk < 3 * 1024**3 else None)
                    if reason and not stopped:
                        stopped = True
                        persist(stop_reason=reason, stop_commit_bytes=memory, stop_disk_bytes=disk)
                        for folder, _ in active:
                            (folder / 'STOP').touch()
                    time.sleep(2)
                return [future.result() for _, future in active]

            pilot_result = supervise([pilot], 600, 'pilot')[0]
            passed = (not stopped and pilot_result['report']['all_starts_matched']
                      and all(row['outcome'] == 'horizon' and row['turns'] == 10 and row['first_city'] is not None
                              for row in pilot_result['rows'])
                      and all(pair['comparable'] for pair in pilot_result['report']['pairs']))
            persist(pilot=pilot_result['rows'], pilot_passed=passed)
            if not passed:
                persist(phase='pilot_failed')
                return
            cap = max(3600, min(10800, int(max(row['seconds'] for row in pilot_result['rows']) * horizon / 5)))
            persist(per_game_seconds=cap)
            comparable = True
            for wave in (pairs[:2], pairs[2:]):
                if stopped:
                    break
                if (root / 'STOP').exists():
                    stopped = True
                    persist(stop_reason='user_stop')
                    break
                results = supervise(wave, cap, 'full_comparison')
                comparable &= all(all(pair['comparable'] for pair in result['report']['pairs'])
                                  for result in results)
                persist(results=state.get('results', []) + [result['rows'] for result in results])
            phase = 'finished' if comparable else 'needs_attention'
            if (root / 'STOP').exists() and not stopped:
                persist(stop_reason='user_stop')
            persist(phase='stopped' if stopped or (root / 'STOP').exists() else phase)
    except BaseException as exc:
        for folder, future in active:
            if not future.done():
                (folder / 'STOP').touch()
        persist(phase='needs_attention', error=repr(exc))
        raise
    finally:
        batch.set_awake(False)


if __name__ == '__main__':
    main()
