"""Audit the repaired local package and select it only after live recovery."""
from pathlib import Path
import json,marshal,types
from PyInstaller.archive.readers import CArchiveReader
ROOT=Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0,str(ROOT))
import paired_comparison as paired
from tools.run_quick_selection_comparison import audit


def main():
    live=paired.read(ROOT/'build/irrigation-recovery-replay-latest.json')
    assert live['phase']=='finished' and live['passed'] and live['injected'] and live['control_errors']==0
    assert live['native_turn_final']>live['injection']['native_turn']
    binary=ROOT/'dist-irrigation-recovery/Civ Auto Player.exe'
    checked=audit(binary,'irrigation-recovery-verified-tests.log',('worker_notice','terrain','workers','unit_readiness','gamestate','paired_comparison'))
    basic=paired.read(ROOT/'build/worker-package-latest.json');folder=Path(basic['folder'])
    manifest=paired.read(folder/'package-manifest.json')
    assert all(paired.digest(folder/name)==digest for name,digest in manifest['sha256'].items())
    assert paired.digest(folder/'Civ Auto Player.exe')==paired.digest(binary)
    assert paired.digest(folder/'Civ Worker.exe')==paired.digest(ROOT/'dist-irrigation-worker/Civ Worker.exe')
    assert paired.digest(basic['archive'])==basic['sha256']
    messages=(folder/'game/ERROR.TXT').read_bytes()
    assert b'*NOWATER' in messages and b'*NOIRR' in messages and 'game/ERROR.TXT' in manifest['sha256']
    assert 'Package verified:' in (ROOT/'build/irrigation-recovery-worker-check.log').read_text()
    fields=('co_code','co_names','co_varnames','co_argcount','co_posonlyargcount','co_kwonlyargcount',
        'co_flags','co_stacksize','co_freevars','co_cellvars','co_exceptiontable')
    def same(a,b):
        if isinstance(a,types.CodeType):
            return isinstance(b,types.CodeType) and all(getattr(a,k)==getattr(b,k) for k in fields) and len(a.co_consts)==len(b.co_consts) and all(same(x,y) for x,y in zip(a.co_consts,b.co_consts))
        return type(a)==type(b) and a==b
    archive=CArchiveReader(str(folder/'Civ Worker.exe'));pyz=archive.open_embedded_archive(next(n for n in archive.toc if n.startswith('PYZ')))
    worker_checks={}
    for name in ('worker_agent','paired_comparison','expansion_trial'):
        code=marshal.loads(archive.extract(name)) if name=='worker_agent' else pyz.extract(name)
        worker_checks[name]=same(compile((ROOT/(name+'.py')).read_bytes(),name+'.py','exec'),code)
    assert all(worker_checks.values()),worker_checks
    release=paired.read(ROOT/'build/unit-readiness-candidate.json');release.update(basic)
    release.update(policy='worker_notice_recovery_v1',bot_sha256=paired.digest(binary),
        worker_sha256=paired.digest(folder/'Civ Worker.exe'),regression_tests=checked['tests'],
        irrigation_recovery=dict(error_resource_required=True,error_resource_sha256=paired.digest(folder/'game/ERROR.TXT'),
            irrigated_city_source_excluded=True,preflight_job_validation=True,bounded_escape_recovery=True,
            live=live,frozen_bot=checked,frozen_worker=worker_checks),server_deployed=False)
    for name in ('civbot.py','worker_notice.py','terrain.py','workers.py','build_worker_bundle.py','worker_agent.py','paired_comparison.py'):
        release['source_sha256'][name]=paired.digest(ROOT/name)
    target=ROOT/'build/irrigation-recovery-candidate.json'
    temporary=target.with_suffix('.tmp');temporary.write_text(json.dumps(release,indent=2));temporary.replace(target)
    paired.write(ROOT/'build'/f"irrigation-recovery-candidate-{release['version']}.json",release)
    print(json.dumps(dict(version=release['version'],regression_tests=release['regression_tests'],
        asset_restored=True,manifest_verified=True,zip_verified=True,worker_checks=worker_checks)))


if __name__=='__main__':main()
