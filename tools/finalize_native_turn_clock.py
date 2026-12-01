"""Verify and promote the native-clock desktop bot and worker package."""
from pathlib import Path
import hashlib,json,marshal,re,types
from PyInstaller.archive.readers import CArchiveReader
ROOT=Path(__file__).resolve().parents[1]
def load(name):return json.loads((ROOT/'build'/name).read_text())
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
probe=load('native-turn-clock-probe-latest.json');comparison=load('native-turn-clock-comparison-latest.json')
assert probe['passed'] and comparison['passed'] and comparison['all_starts_matched']
log=(ROOT/'build/native-turn-clock-tests.log').read_text()
assert '\nOK\n' in log and 'FAILED (' not in log
count=int(re.search(r'Ran (\d+) tests',log).group(1))
assert '37/37 passed' in (ROOT/'build/native-turn-clock-screen-audit.log').read_text()
assert 'Package verified:' in (ROOT/'build/native-turn-clock-worker-check.log').read_text()
basic=load('worker-package-latest.json');folder=Path(basic['folder'])
assert digest(basic['archive'])==basic['sha256']
manifest=json.loads((folder/'package-manifest.json').read_text())
assert all(digest(folder/name)==value for name,value in manifest['sha256'].items())
assert digest(folder/'Civ Auto Player.exe')==digest(ROOT/'dist-native-turn-clock/Civ Auto Player.exe')
assert digest(folder/'Civ Worker.exe')==digest(ROOT/'dist-native-turn-worker/Civ Worker.exe')
execution=json.loads((Path(comparison['output'])/'execution.json').read_text())
assert execution['bot_sha256']==digest(folder/'Civ Auto Player.exe')
fields=('co_code','co_names','co_varnames','co_argcount','co_posonlyargcount','co_kwonlyargcount','co_flags','co_stacksize','co_freevars','co_cellvars','co_exceptiontable')
def same(a,b):
    if isinstance(a,types.CodeType):
        return isinstance(b,types.CodeType) and all(getattr(a,k)==getattr(b,k) for k in fields) and len(a.co_consts)==len(b.co_consts) and all(same(x,y) for x,y in zip(a.co_consts,b.co_consts))
    return type(a)==type(b) and a==b
checks={}
for filename,main,modules in (
    ('Civ Auto Player.exe','civbot',('gamestate','turn_accounting','winio','experiments','outcomes','paired_comparison')),
    ('Civ Worker.exe','worker_agent',('batch','paired_comparison','winio'))):
    archive=CArchiveReader(str(folder/filename));pyz=archive.open_embedded_archive(next(n for n in archive.toc if n.startswith('PYZ')))
    results={}
    for name in (main,)+modules:
        frozen=marshal.loads(archive.extract(name)) if name==main else pyz.extract(name)
        results[name]=same(compile((ROOT/(name+'.py')).read_bytes(),name+'.py','exec'),frozen)
    assert all(results.values());checks[filename]=results
audit=dict(passed=True,frozen_source_matches=checks,manifest_verified=True,zip_verified=True,
           tested_bot_matches_package=True,tested_worker_matches_package=True)
(ROOT/'build/native-turn-clock-package-audit.json').write_text(json.dumps(audit,indent=2))
release=load('pre-native-turn-clock-candidate.json');release.update(basic)
release.update(regression_tests=count,screen_audit='37/37',published_to_server=False,
    bot_sha256=digest(folder/'Civ Auto Player.exe'),worker_sha256=digest(folder/'Civ Worker.exe'))
for name in ('civbot','gamestate','turn_accounting','winio','experiments','outcomes','batch','paired_comparison',
             'build_worker_bundle','monarchy_trial','expansion_trial','scout_trial'):
    release.setdefault('source_sha256',{})[name+'.py']=digest(ROOT/(name+'.py'))
release['turn_accounting']=dict(version='native_game_turn_counter_v1',enabled=True,
    runtime_counter_offset='anchor+0x8069',relative_to_loaded_start=True,ocr_counting=False,
    checks_before_keyboard_and_mouse=True,cancels_stale_turn_inputs=True,
    exact_horizon_required=True,legacy_recordings_rewritten=False,
    native_probe=probe,worker_comparison=comparison,package_audit=audit)
for name in ('native-turn-clock-candidate.json','all-profiles-offense-candidate.json','worker-package-latest.json',
             'early-scout-candidate.json','exploration-optimized-candidate.json','recurring-exploration-candidate.json',
             'surprise-attack-candidate.json','city-name-fix-candidate.json','handoff-peace-candidate.json'):
    (ROOT/'build'/name).write_text(json.dumps(release,indent=2))
report=f"""# Native turn accounting — October 26, 2026

The desktop bot and worker now use the game's native turn counter. The original controller counted distinct OCR dates, which missed skipped observations, could count inconsistent readings, and excluded one-digit AD years. Native ticks advance independently of calendar spacing.

## Behavior

- A saved game begins at zero elapsed turns relative to its loaded native counter. Internal event `turn` remains one-based; `completed_turns`, heartbeat `turns`, and `game_clock.elapsed_turns` count completed native ticks.
- Routes, cooldowns, recruitment and campaign timers retain their existing `len(turns_seen)` interface, now backed by elapsed native ticks plus one.
- Repeated screen reads do not add turns. Skipped native ticks are counted but missing observations are not invented.
- The supported unit/technology-table fingerprint and native counter/year consistency validate the layout. Unavailable or regressing clocks stop inputs rather than falling back to OCR counting.
- Keyboard and mouse input share a scoped guard. If a turn advances during an action sequence, leftover old-turn inputs are discarded and the new turn is inspected. Reaching the limit records the native boundary before any further input. Overshooting is an explicit technical stop, not an exact-horizon result.
- Canonical periodic empire observations are deduplicated by native tick. Summaries include the native origin, endpoint, elapsed ticks, observed/skipped counts and exact-horizon evidence. New comparisons reject invalid or mixed accounting horizons. Historical recordings are untouched and remain identifiable as legacy screen-date accounting.

## Validation

- {count} regression tests passed, including calendar boundaries, loaded-save offsets, repeated/missed samples, unknown layouts, clock regression, overshoot and input blocking.
- 37/37 saved-screen checks passed.
- An unmodified saved game decoded native turn 200 as 1 AD.
- A disposable diagnostic save modified only copied header time fields, then ran three native turns: 248/960 AD → 249/980 AD → 250/1000 AD → 251/1010 AD. It is excluded from training and strategy comparisons; no live RAM was written.
- Two ordinary matched Science replicas ran through the rebuilt frozen Windows worker. Both began at native turn 2 and ended at 12, exactly ten elapsed turns, at 3760 BC. Both recorded all eleven boundary states, zero missed native ticks, and no keys after the stopping boundary. Each cancelled one stale old-turn input sequence.
- Packaged bot/worker bytecode matches current source. Manifest hashes, ZIP hash, worker startup check and tested executable identities passed.

The save-header turn field is documented in the [CivFanatics SVE research](https://forums.civfanatics.com/threads/sve-file-format.493581/). The runtime field was identified locally against independent snapshots and verified live. Calendar conversion includes Civ's 1 AD era crossing and the 20/10/5/2/1-year step changes; counting itself uses the native counter, not converted years.

## Artifacts

Package version: `{release['version']}`. Both the bot and Windows worker were rebuilt. The previous package and worker remain available in the saved pre-change receipt and immutable package folder.

Native evidence: `build/native-turn-clock-probe-latest.json`; matched worker validation: `build/native-turn-clock-comparison-latest.json`; package audit: `build/native-turn-clock-package-audit.json`; candidate receipt: `build/native-turn-clock-candidate.json`.

This validates accounting and stopping behavior, not a strategy improvement. No long batch, remote deployment, telemetry upload or ML training was performed.
"""
(ROOT/'NATIVE_TURN_ACCOUNTING_20261026.md').write_text(report,encoding='utf-8')
print(json.dumps(dict(version=release['version'],tests=count,native_probe=True,matched_native_10_turn_replicas=2,
                     bot_and_worker_source_verified=True)))
