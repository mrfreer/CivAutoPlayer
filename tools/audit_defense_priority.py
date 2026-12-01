"""Freeze source evidence for the active reinforcement-priority comparison."""
from pathlib import Path
import hashlib,json,marshal,re,types
from PyInstaller.archive.readers import CArchiveReader
ROOT=Path(__file__).resolve().parents[1]
receipt=json.loads((ROOT/'build/defense-priority-comparison-latest.json').read_text());root=Path(receipt['output'])
binary=Path(receipt.get('bot',str(ROOT/'dist-learned-defense-priority/Civ Auto Player.exe')))
assert hashlib.sha256(binary.read_bytes()).hexdigest()==receipt['bot_sha256']
assert hashlib.sha256((root/'model.json').read_bytes()).hexdigest()==receipt['model_sha256']
archive=CArchiveReader(str(binary));pyz=archive.open_embedded_archive(next(n for n in archive.toc if n.startswith('PYZ')))
fields=('co_code','co_names','co_varnames','co_argcount','co_posonlyargcount','co_kwonlyargcount','co_flags','co_stacksize','co_freevars','co_cellvars','co_exceptiontable')
def same(a,b):
    if isinstance(a,types.CodeType):return isinstance(b,types.CodeType) and all(getattr(a,k)==getattr(b,k) for k in fields) and len(a.co_consts)==len(b.co_consts) and all(same(x,y) for x,y in zip(a.co_consts,b.co_consts))
    return type(a)==type(b) and a==b
checks={};source=root/'audited-source';source.mkdir(exist_ok=True)
for name in ('civbot','defense_trial','learned_defense','learned_defense_data','city_danger_data','paired_comparison','batch','expansion_trial','turn_accounting','city_security'):
    raw=(ROOT/(name+'.py')).read_bytes();(source/(name+'.py')).write_bytes(raw)
    frozen=marshal.loads(archive.extract(name)) if name=='civbot' else pyz.extract(name)
    checks[name]=same(compile(raw,name+'.py','exec'),frozen)
assert all(checks.values()),checks
suffix='v2-' if 'priority-v2' in str(binary) else ''
tests=(ROOT/f'build/defense-priority-{suffix}full-tests.log').read_text();assert re.search(r'\nOK\s',tests) and 'FAILED (' not in tests
count=int(re.search(r'Ran (\d+) tests',tests).group(1));assert '37/37 passed' in (ROOT/f'build/defense-priority-{suffix}screen-audit.log').read_text()
audit=dict(passed=True,frozen_source_matches=checks,regression_tests=count,screen_checks='37/37',model_sha256=receipt['model_sha256'],bot_sha256=receipt['bot_sha256'],
    stable_release_promoted=False,local_only=True,scope='Four 20-tick games: two A/B pairs, one prepared real-threat saved position, paired bot seeds 9001 and 10001.')
(root/'BUILD_AUDIT.json').write_text(json.dumps(audit,indent=2));(ROOT/'build/defense-priority-audit.json').write_text(json.dumps(audit,indent=2));print(json.dumps(audit))
