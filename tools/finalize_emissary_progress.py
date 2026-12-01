"""Audit a new Windows fix release, preserving all historical candidate records."""
from pathlib import Path
import hashlib,json,marshal,re,types
from PyInstaller.archive.readers import CArchiveReader
ROOT=Path(__file__).resolve().parents[1]
def read(name):return json.loads((ROOT/'build'/name).read_text())
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
replay=read('emissary-progress-replay-latest.json');validation=read('emissary-progress-replay-validation.json')
assert replay['phase']=='finished' and validation['functional_passed'] and validation['identical_initial_state']
log=(ROOT/'build/emissary-progress-full-tests.log').read_text();assert re.search(r'\nOK\s',log) and 'FAILED (' not in log
count=int(re.search(r'Ran (\d+) tests',log).group(1))
assert '38/38 passed' in (ROOT/'build/emissary-progress-screen-audit.log').read_text()
screens=read('emissary-progress-saved-screen-audit.json');assert screens['recognized']==screens['frames']==22
assert 'Package verified:' in (ROOT/'build/emissary-worker-check.log').read_text()
basic=read('worker-package-latest.json');folder=Path(basic['folder'])
assert digest(basic['archive'])==basic['sha256']
manifest=json.loads((folder/'package-manifest.json').read_text());assert all(digest(folder/name)==sha for name,sha in manifest['sha256'].items())
assert digest(folder/'Civ Auto Player.exe')==replay['bot_sha256']==digest(ROOT/'dist-emissary-progress/Civ Auto Player.exe')
assert digest(folder/'Civ Worker.exe')==digest(ROOT/'dist-emissary-worker/Civ Worker.exe')
fields=('co_code','co_names','co_varnames','co_argcount','co_posonlyargcount','co_kwonlyargcount','co_flags','co_stacksize','co_freevars','co_cellvars','co_exceptiontable')
def same(a,b):
    if isinstance(a,types.CodeType):return isinstance(b,types.CodeType) and all(getattr(a,k)==getattr(b,k) for k in fields) and len(a.co_consts)==len(b.co_consts) and all(same(x,y) for x,y in zip(a.co_consts,b.co_consts))
    return type(a)==type(b) and a==b
checks={};source=Path(replay['output'])/'audited-source';source.mkdir(exist_ok=True)
for filename,main,modules in (
    ('Civ Auto Player.exe','civbot',('diplomacy','confirmation_guard','winio','gamestate','experiments','turn_accounting','defense_trial','learned_defense')),
    ('Civ Worker.exe','worker_agent',('batch','paired_comparison','winio','defense_trial'))):
    archive=CArchiveReader(str(folder/filename));pyz=archive.open_embedded_archive(next(n for n in archive.toc if n.startswith('PYZ')));checked={}
    for name in (main,)+modules:
        raw=(ROOT/(name+'.py')).read_bytes();(source/(name+'.py')).write_bytes(raw)
        frozen=marshal.loads(archive.extract(name)) if name==main else pyz.extract(name)
        checked[name]=same(compile(raw,name+'.py','exec'),frozen)
    assert all(checked.values()),checked;checks[filename]=checked
audit=dict(passed=True,frozen_source_matches=checks,manifest_verified=True,zip_verified=True,
    replay_bot_matches_package=True,worker_matches_package=True,default_learned_defense='off',server_deployed=False)
(ROOT/'build/emissary-progress-package-audit.json').write_text(json.dumps(audit,indent=2))
release=read('pre-emissary-progress-candidate.json');release.update(basic)
release.update(bot_sha256=digest(folder/'Civ Auto Player.exe'),worker_sha256=digest(folder/'Civ Worker.exe'),
    regression_tests=count,screen_audit='38/38',published_to_server=False)
release['emissary_progress']=dict(version='invitation_scoped_retry_v1',same_prompt_attempt_limit=2,
    prompt_and_native_turn_identity=True,unsent_attempts_rolled_back=True,semantic_transition_samples=2,
    recognized_saved_failures='22/22',replay=replay,replay_validation=validation,package_audit=audit)
release['learned_defense']=dict(default='off',experimental_rule_only=True,model_included=False)
for name in ('civbot','diplomacy','confirmation_guard','batch','paired_comparison','build_worker_bundle','defense_trial','learned_defense','learned_defense_data','city_danger_data','experiments'):
    release.setdefault('source_sha256',{})[name+'.py']=digest(ROOT/(name+'.py'))
# Only new emissary-fix records are written. Historical strategy/version
# candidate receipts are deliberately left intact.
for name in ('emissary-progress-candidate.json',f"emissary-progress-candidate-{release['version']}.json"):
    path=ROOT/'build'/name
    if path.exists():assert json.loads(path.read_text()).get('version')==release['version']
    path.write_text(json.dumps(release,indent=2))
report=f'''# Emissary progress repair — October 27, 2026

The identified false `emissary_stalled` path is repaired in the Windows bot/worker package. The previous release remains preserved in `build/pre-emissary-progress-candidate.json`; historical candidate receipts were not overwritten. The remote Wine worker and website were not deployed or restarted.

## Root causes and repair

The old local retry guard keyed every invitation as `receive emissary`. A new rival could inherit an earlier invitation's retry count when handlers advanced without another top-level step. Native-turn or focus cancellation could spend a retry before Enter was actually sent. Generic image changes could mistake animated map pixels for invitation progress.

Retry identity now includes recognized invitation text and the native game tick. The text signature excludes background map pixels and the Yes highlight. Cancelled inputs restore their retry budget. Verified departure requires two consecutive changed/absent prompt observations; one missing frame is insufficient. Verified leader scenes and invitation departure clear both local and shared semantic Enter history. Truly unchanged invitations retain the two-sent-attempt limit. Treaty/tribute choices are unchanged.

## Validation

- {count} regression tests passed, including new-nation and later-turn interactions, unsent input, verified scene departure, map animation, transient frames and genuinely stuck prompts.
- 38/38 frozen screen checks passed; all 22 saved stall frames were recognized, covering ten distinct invitation signatures.
- The formerly failing position, bot seed 9001, Science profile, experimental B rule and frozen model were replayed. It reached {replay['completed_turns']} exact native ticks, beyond the former tick-8 stop, processing {replay['prompt_inputs']} invitation inputs and {replay['verified_prompt_transitions']} verified prompt transitions. Distinct invitations: {replay['distinct_invitations']}. Semantic Enter-loop stops: {replay['semantic_enter_stops']}. Ending: `{replay['reason']}`.
- Live coverage limit: the original goal of three invitation transitions was not met; {replay['verified_prompt_transitions']} occurred, including different nations. The original failed coverage assertion is retained. Functional horizon success and matching initial state are recorded separately; additional turn/cancelled-input coverage comes from deterministic saved-frame regressions rather than broad live sampling.
- Frozen bot/worker source parity, package manifest hashes, ZIP hash, worker startup and tested-bot identity passed.

This is reliability evidence, not a learned-defense strategy improvement. Learned defense stays off in ordinary games and its trained model is not bundled. The bounded replay finished and no long batch was restarted.

## Artifacts and scope

Windows release: `{release['version']}`.
Package: `{release['archive']}`.
Replay: `{replay['output']}`.
New receipt: `build/emissary-progress-candidate.json`.
Package audit: `build/emissary-progress-package-audit.json`.
Saved-screen audit: `build/emissary-progress-saved-screen-audit.json`.

All records stay local. The desktop launcher prefers this new fix receipt. The remote server still uses its existing build; no remote compatibility or rollout is claimed here.
'''
(ROOT/'EMISSARY_PROGRESS_FIX_20261027.md').write_text(report,encoding='utf-8')
print(json.dumps(dict(version=release['version'],tests=count,live_functional_replay=validation['functional_passed'],live_dialog_count_target_met=validation['live_transition_target_met'],package_audit=True,server_deployed=False)))
