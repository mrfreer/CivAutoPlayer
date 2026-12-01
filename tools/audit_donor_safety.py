"""Verify the tested frozen build and archive this trial's source evidence."""
from pathlib import Path
import json,hashlib,marshal,re,types
from PyInstaller.archive.readers import CArchiveReader
ROOT=Path(__file__).resolve().parents[1]
receipt=json.loads((ROOT/'build/donor-safety-comparison-latest.json').read_text());root=Path(receipt['output']);binary=Path(receipt['bot'])
assert hashlib.sha256(binary.read_bytes()).hexdigest()==receipt['bot_sha256']
archive=CArchiveReader(str(binary));pyz=archive.open_embedded_archive(next(n for n in archive.toc if n.startswith('PYZ')))
fields=('co_code','co_names','co_varnames','co_argcount','co_posonlyargcount','co_kwonlyargcount','co_flags','co_stacksize','co_freevars','co_cellvars','co_exceptiontable')
def same(a,b):
    if isinstance(a,types.CodeType):return isinstance(b,types.CodeType) and all(getattr(a,k)==getattr(b,k) for k in fields) and len(a.co_consts)==len(b.co_consts) and all(same(x,y) for x,y in zip(a.co_consts,b.co_consts))
    return type(a)==type(b) and a==b
checks={};source=root/'audited-source';source.mkdir(exist_ok=True)
for name in ('civbot','donor_safety','defense_trial','diplomacy','confirmation_guard','paired_comparison','batch','expansion_trial','turn_accounting','city_security'):
    raw=(ROOT/(name+'.py')).read_bytes();(source/(name+'.py')).write_bytes(raw)
    frozen=marshal.loads(archive.extract(name)) if name=='civbot' else pyz.extract(name)
    checks[name]=same(compile(raw,name+'.py','exec'),frozen)
assert all(checks.values()),checks
log=(ROOT/'build/donor-safety-full-tests.log').read_text();assert re.search(r'\nOK\s',log) and 'FAILED (' not in log
count=int(re.search(r'Ran (\d+) tests',log).group(1));assert '38/38 passed' in (ROOT/'build/donor-safety-screen-audit.log').read_text()
audit=dict(passed=True,regression_tests=count,screen_checks='38/38',frozen_source_matches=checks,
    learned_destination_ranking=False,defense_model_loaded=False,stable_release_promoted=False,server_changed=False)
(root/'BUILD_AUDIT.json').write_text(json.dumps(audit,indent=2));(ROOT/'build/donor-safety-audit.json').write_text(json.dumps(audit,indent=2));print(json.dumps(audit))
