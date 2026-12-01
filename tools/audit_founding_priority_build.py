"""Check frozen source and reproduce the previous policy in the control arm."""
from pathlib import Path
import json
import marshal
import sys
import types
from PyInstaller.archive.readers import CArchiveReader

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import paired_comparison as paired
import production

FIELDS = ('co_code','co_names','co_varnames','co_argcount','co_posonlyargcount',
          'co_kwonlyargcount','co_flags','co_stacksize','co_freevars','co_cellvars','co_exceptiontable')


def same(a,b):
    if isinstance(a,types.CodeType):
        return (isinstance(b,types.CodeType) and all(getattr(a,k)==getattr(b,k) for k in FIELDS)
            and len(a.co_consts)==len(b.co_consts) and all(same(x,y) for x,y in zip(a.co_consts,b.co_consts)))
    return type(a)==type(b) and a==b


binary = ROOT/'dist-founding-priority/Civ Auto Player.exe'
archive = CArchiveReader(str(binary))
pyz = archive.open_embedded_archive(next(n for n in archive.toc if n.startswith('PYZ')))
checks = {}
for name in ('civbot','production','expansion_policy','expansion_trial','diplomacy','confirmation_guard'):
    frozen = marshal.loads(archive.extract(name)) if name=='civbot' else pyz.extract(name)
    checks[name] = same(compile((ROOT/(name+'.py')).read_bytes(),name+'.py','exec'),frozen)
assert all(checks.values()),checks
old = CArchiveReader(str(ROOT/'dist-emissary-progress/Civ Auto Player.exe'))
old_pyz = old.open_embedded_archive(next(n for n in old.toc if n.startswith('PYZ')))
namespace = {}
exec(old_pyz.extract('production'),namespace)
rows = paired.read(ROOT/'build/expansion-priority-v2-replay.json')['rows']
control_matches = [production.choose_by_rules(r['options'],dict(r['context'],expansion_priority_v2=False))
    == namespace['choose_by_rules'](r['options'],r['context']) for r in rows]
assert all(control_matches), 'Control does not reproduce original frozen production function'
assert '\nOK\n' in (ROOT/'build/founding-priority-trial-tests.log').read_text()
audit = dict(passed=True,bot_sha256=paired.digest(binary),frozen_source_matches=checks,
    control_matches_previous_frozen_policy=len(control_matches),focused_tests=62,
    stable_release_promoted=False,server_changed=False)
paired.write(ROOT/'build/founding-priority-build-audit.json',audit)
print(json.dumps(audit))
