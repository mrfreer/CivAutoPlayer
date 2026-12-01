"""Local, opt-in identification reuse comparison with ordinary input timing."""
from pathlib import Path
from datetime import datetime,timezone
import json,marshal,re,shutil,subprocess,sys,time,types
from PyInstaller.archive.readers import CArchiveReader
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import batch
import paired_comparison as paired
from launch_attacking_12hour import free_commit
from tools.run_controller_speed_benchmark import summarize_speed


def audit(binary,log_name='quick-selection-full-tests.log',extra_modules=()):
    archive=CArchiveReader(str(binary));pyz=archive.open_embedded_archive(next(n for n in archive.toc if n.startswith('PYZ')))
    fields=('co_code','co_names','co_varnames','co_argcount','co_posonlyargcount','co_kwonlyargcount',
        'co_flags','co_stacksize','co_freevars','co_cellvars','co_exceptiontable')
    def same(a,b):
        if isinstance(a,types.CodeType):
            return isinstance(b,types.CodeType) and all(getattr(a,k)==getattr(b,k) for k in fields) and len(a.co_consts)==len(b.co_consts) and all(same(x,y) for x,y in zip(a.co_consts,b.co_consts))
        return type(a)==type(b) and a==b
    checks={}
    for name in ('civbot','quick_selection','unit_registry','unit_selection','expansion_trial','winio','production','expansion_policy','diplomacy','confirmation_guard')+tuple(extra_modules):
        frozen=marshal.loads(archive.extract(name)) if name=='civbot' else pyz.extract(name)
        checks[name]=same(compile((ROOT/(name+'.py')).read_bytes(),name+'.py','exec'),frozen)
    assert all(checks.values()),checks
    log=(ROOT/'build'/log_name).read_text()
    assert '\nOK\n' in log and 'FAILED (' not in log
    return dict(frozen_source_matches=checks,tests=int(re.search(r'Ran (\d+) tests',log).group(1)))


def summaries(folder):
    rows=summarize_speed(folder)
    for row in rows:
        events=[]
        for p in (folder/'jobs'/row['job']).glob('attempt/episodes/*/events.jsonl'):
            events.extend(json.loads(line) for line in p.read_text().splitlines())
        row['identification']={k:sum(e['type']==k for e in events) for k in (
            'selection_full_burst','selection_quick_verified','selection_quick_fallback',
            'selection_quick_input_rejected','selection_changed_before_order')}
        row['quick_policy']=[e for e in events if e['type']=='quick_selection_policy']
        row['cross_unit_verified']=sum(e['type']=='selection_quick_verified' and e.get('cross_unit',False) for e in events)
        row['fallback_reasons']={reason:sum(e['type']=='selection_quick_fallback' and e.get('reason')==reason for e in events)
            for reason in {e.get('reason') for e in events if e['type']=='selection_quick_fallback'}}
    return rows


def main():
    latest=ROOT/'build/quick-selection-comparison-latest.json'
    if latest.exists() and paired.read(latest).get('phase')!='finished':raise RuntimeError('Existing identification comparison requires review')
    if paired.read(ROOT/'build/controller-speed-benchmark-latest.json')['phase']!='finished':raise RuntimeError('Earlier timing benchmark still active')
    if free_commit()<3*1024**3 or shutil.disk_usage(ROOT).free<3*1024**3:raise RuntimeError('Insufficient memory/disk reserve')
    binary=ROOT/'dist-quick-selection/Civ Auto Player.exe';checks=audit(binary)
    package=Path(paired.read(ROOT/'build/emissary-progress-candidate.json')['folder'])
    early=Path(paired.read(ROOT/'build/early-scout-starts-latest.json')['output'])/'start-01/CIVIL0.SVE'
    late=ROOT/'comparisons/learned-defense-priority-20261027T192609Z/map-01/starts/start-01/CIVIL0.SVE'
    root=ROOT/'comparisons'/('quick-selection-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'));root.mkdir()
    (root/'PROTOCOL.md').write_text('A: existing full identification bursts. B: reuse an exact previously verified unit for at most ten seconds, within the same native turn, civilization, selected ID, unit identity roster and city anchors. Require fresh panel/moves, verified textured viewport alignment, two screen/memory samples and a fresh exact-ID/roster check immediately before sending a quick-path order. Changed selection, roster, native turn, dialogs, ambiguous alignment or expiry invalidate reuse; fall back to the unchanged full burst. Identical stacked units remain distinct by memory selector. Both arms use normal 150ms timing, normal key hold and all standard native-turn/Enter safeguards; shorter-wait experiment is off. Same Surprise Attack profile and founding-priority-v2 strategy. Two ordinary saved positions: turn-2 capital for 30 native ticks, later multi-city position for 10. Four games, two workers, matched saves/maps/glyphs/build and paired seeds; early A/B, late B/A. Primary: active seconds per native tick and full bursts avoided. Secondary: verified quick reads, fallback reasons, late input rejections, selection retries, control errors, unverified actions, exact horizons and technical endings. Few/no cache hits is a coverage limit; zero rejection events is not independent proof of zero wrong-unit actions. Different trajectories/action counts confound timing; technical failures censor pairs. Local-only, no training, uploads, server deployment or automatic policy promotion. Twenty-minute per-game cap, five-minute native-progress watchdog. Root STOP propagates to both workers.\n')
    source=root/'audited-source';source.mkdir()
    for name in ('civbot.py','quick_selection.py','unit_registry.py','unit_selection.py','expansion_trial.py','production.py','expansion_policy.py','winio.py','batch.py','paired_comparison.py','tools/run_quick_selection_comparison.py'):
        shutil.copyfile(ROOT/name,source/Path(name).name)
    receipt=dict(output=str(root),phase='starting',bot=str(binary),bot_sha256=paired.digest(binary),
        audit=checks,workers=2,games=4,turns_by_position=[30,10],normal_input_timing=True,
        local_only=True,started=datetime.now(timezone.utc).isoformat())
    def persist():paired.write(latest,receipt);paired.write(root/'session.json',receipt)
    children=[];persist()
    try:
        batch.set_awake(True)
        for index,(start,ticks) in enumerate(((early,30),(late,10)),1):
            folder=root/f'position-{index:02d}'
            plan=paired.prepare(folder,[start],turns=ticks,profile_a='surprise-attack',profile_b='surprise-attack',variant_b='quick_selection')
            if index==2:
                plan['jobs'].reverse()
                for job in plan['jobs']:job['seed']+=1000
                paired.write(folder/'plan.json',plan)
            (folder/'TELEMETRY_LOCAL_ONLY').write_text('Local identification comparison. No uploads or training.\n')
            command=[sys.executable,str(ROOT/'paired_comparison.py'),'run','--output',str(folder),'--bot',str(binary),
                '--dosbox',str(package/'dosbox/DOSBox.exe'),'--base-config',str(package/'dosbox-base.conf'),
                '--game-dir',str(package/'game'),'--glyph-template',str(package/'comparison-glyphs.json'),
                '--background-window','--max-seconds','1200','--stall-seconds','300']
            log=(folder/'runner.log').open('w');child=subprocess.Popen(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
            children.append((child,log,folder))
        receipt.update(phase='running',pids=[p.pid for p,_,_ in children]);persist();print(json.dumps(receipt),flush=True)
        while any(p.poll() is None for p,_,_ in children):
            if (root/'STOP').exists():
                for _,_,folder in children:(folder/'STOP').touch()
            time.sleep(2)
        receipt.update(phase='finished',finished=datetime.now(timezone.utc).isoformat(),
            exit_codes=[p.returncode for p,_,_ in children],
            reports=[paired.read(folder/'comparison-report.json') for _,_,folder in children],
            identification=[dict(position=folder.name,runs=summaries(folder)) for _,_,folder in children])
        receipt['complete']=all(r['complete'] for r in receipt['reports'])
        receipt['starts_matched']=all(r['all_starts_matched'] for r in receipt['reports']);persist()
    except BaseException as exc:
        receipt.update(phase='needs_attention',error=repr(exc));persist();raise
    finally:
        for child,log,folder in children:
            if child.poll() is None:
                (folder/'STOP').touch()
                try:child.wait(timeout=30)
                except subprocess.TimeoutExpired:child.terminate()
            log.close()
        batch.set_awake(False)


if __name__=='__main__':main()
