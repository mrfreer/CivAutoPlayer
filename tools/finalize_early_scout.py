"""Verify and promote the local first-scout release after the matched trial."""
from pathlib import Path
import hashlib,json,marshal,re,types
from PyInstaller.archive.readers import CArchiveReader

ROOT=Path(__file__).resolve().parents[1]
def read(name):return json.loads((ROOT/'build'/name).read_text())
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
trial=read('early-first-scout-comparison-latest.json')
assert trial['complete'] and trial['all_starts_matched'] and trial['exit_codes']==[0,0]
results=read('early-first-scout-results.json')
assert len(results['rows'])==4 and all(r['outcome']=='horizon' and r['turns']==100 for r in results['rows'])
log=(ROOT/'build/early-scout-default-tests.log').read_text()
assert '\nOK\n' in log and 'FAILED (' not in log
count=int(re.search(r'Ran (\d+) tests',log).group(1))
assert '37/37 passed' in (ROOT/'build/early-scout-default-screen-audit.log').read_text()
assert 'Package verified:' in (ROOT/'build/early-scout-worker-check.log').read_text()
basic=read('worker-package-latest.json');folder=Path(basic['folder'])
assert digest(basic['archive'])==basic['sha256']
manifest=json.loads((folder/'package-manifest.json').read_text())
assert all(digest(folder/name)==value for name,value in manifest['sha256'].items())
archive=CArchiveReader(str(folder/'Civ Auto Player.exe'))
pyz=archive.open_embedded_archive(next(n for n in archive.toc if n.startswith('PYZ')))
fields=('co_code','co_names','co_varnames','co_argcount','co_posonlyargcount','co_kwonlyargcount','co_flags','co_stacksize','co_freevars','co_cellvars','co_exceptiontable')
def same(a,b):
    if isinstance(a,types.CodeType):
        return (isinstance(b,types.CodeType) and all(getattr(a,k)==getattr(b,k) for k in fields)
            and len(a.co_consts)==len(b.co_consts) and all(same(x,y) for x,y in zip(a.co_consts,b.co_consts)))
    return type(a)==type(b) and a==b
modules=('civbot','production','exploration','exploration_director','expansion_trial','paired_comparison','scout_trial')
checks={name:same(compile((ROOT/(name+'.py')).read_bytes(),name+'.py','exec'),
    marshal.loads(archive.extract(name)) if name=='civbot' else pyz.extract(name)) for name in modules}
assert all(checks.values())
audit=dict(passed=True,frozen_source_matches=checks,manifest_bad_files=[],zip_matches=True)
(ROOT/'build/early-scout-package-audit.json').write_text(json.dumps(audit,indent=2))
release=read('pre-early-scout-candidate.json');release.update(basic)
release.update(regression_tests=count,screen_audit='37/37',published_to_server=False,
    bot_sha256=digest(folder/'Civ Auto Player.exe'),worker_sha256=digest(folder/'Civ Worker.exe'))
for name in modules:
    release.setdefault('source_sha256',{})[name+'.py']=digest(ROOT/(name+'.py'))
release['source_sha256']['build_worker_bundle.py']=digest(ROOT/'build_worker_bundle.py')
release['early_scout']=dict(version='early_first_land_scout_v1',ordinary_games_enabled=True,
    profiles=['army-aggressive','builder','balanced','science','surprise-attack'],
    quiet_city_max_size=2,early_empire_max_cities=2,minimum_guard_retained=1,
    no_threat_disorder_or_recent_capture=True,other_comparisons_use_current_default=True,
    explicit_old_control=dict(rule='early_first_scout',variant='control'),
    native_comparison=results,native_trial_bot_sha256=trial['bot_sha256'],
    trial_source_snapshot=str(ROOT/'build/early-scout-trial-source'),
    package_audit=audit,ordinary_game_win_rate_benefit_verified=False)
for name in ('early-scout-candidate.json','all-profiles-offense-candidate.json','worker-package-latest.json',
             'exploration-optimized-candidate.json','recurring-exploration-candidate.json',
             'surprise-attack-candidate.json','city-name-fix-candidate.json','handoff-peace-candidate.json'):
    (ROOT/'build'/name).write_text(json.dumps(release,indent=2))
report=ROOT/'EARLY_SCOUT_COMPARISON_20261026.md'
text=report.read_text(encoding='utf-8')
text+=f"\nFinal package validation: {count} tests passed; 37/37 saved screens passed; worker, manifest, ZIP, and frozen source checks passed. Local package version: {release['version']}. The first-scout rule is enabled for ordinary games; only this rule's explicit old-control arm disables it. Other comparisons keep the current scout default in both arms.\n"
text+="\nThe trial greatly increased discovery on both maps. Expansion was mixed: second-city timing was one turn later on map 1 and six turns earlier on map 2; at turn 100, cities were 3 versus 3 on map 1 and 3 versus 4 on map 2 (trial versus current). All four reached 100 turns without a technical stop. This justifies the requested scouting change as a pilot, with an explicit expansion tradeoff to monitor.\n"
report.write_text(text,encoding='utf-8')
print(json.dumps(dict(version=release['version'],tests=count,matched_maps=2,trial_games=4,turns_per_game=100)))
