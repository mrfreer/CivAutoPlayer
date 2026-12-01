"""Bounded desktop timing A/B; no uploads and no automatic release promotion."""
from pathlib import Path
from datetime import datetime,timezone
import json,marshal,shutil,subprocess,sys,time,types
from PyInstaller.archive.readers import CArchiveReader
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import paired_comparison as paired
import batch
from launch_attacking_12hour import free_commit


def summarize_speed(folder):
    rows=[]
    for resultpath in folder.glob('jobs/*/result.json'):
        events=[]
        for path in resultpath.parent.glob('attempt/episodes/*/events.jsonl'):
            events.extend(json.loads(line) for line in path.read_text().splitlines())
        clocks=[e for e in events if e['type']=='game_clock']
        result=paired.read(resultpath)
        row=dict(job=resultpath.parent.name,reason=result['reason'],outcome=result['outcome'])
        if clocks:
            wall=(datetime.fromisoformat(clocks[-1]['time'])-datetime.fromisoformat(clocks[0]['time'])).total_seconds()
            ticks=clocks[-1]['native_turn']-clocks[0]['native_turn']
            row.update(native_ticks=ticks,active_wall_seconds=wall,seconds_per_tick=wall/ticks if ticks else None)
        row['events']={k:sum(e['type']==k for e in events) for k in (
            'control_error','input_retry_stalled','unit_selection_retry_started','emissary_prompt_input',
            'game_turn_changed_before_input','action_unverified')}
        row['timing_policy']=[e for e in events if e['type']=='controller_timing_policy']
        rows.append(row)
    return rows


def audit(binary):
    archive=CArchiveReader(str(binary));pyz=archive.open_embedded_archive(next(n for n in archive.toc if n.startswith('PYZ')))
    fields=('co_code','co_names','co_varnames','co_argcount','co_posonlyargcount','co_kwonlyargcount',
        'co_flags','co_stacksize','co_freevars','co_cellvars','co_exceptiontable')
    def same(a,b):
        if isinstance(a,types.CodeType):
            return isinstance(b,types.CodeType) and all(getattr(a,k)==getattr(b,k) for k in fields) and len(a.co_consts)==len(b.co_consts) and all(same(x,y) for x,y in zip(a.co_consts,b.co_consts))
        return type(a)==type(b) and a==b
    checks={}
    for name in ('civbot','winio','expansion_trial','expansion_policy','production','diplomacy','confirmation_guard'):
        code=marshal.loads(archive.extract(name)) if name=='civbot' else pyz.extract(name)
        checks[name]=same(compile((ROOT/(name+'.py')).read_bytes(),name+'.py','exec'),code)
    assert all(checks.values()),checks
    log=(ROOT/'build/controller-speed-v2-full-tests.log').read_text()
    assert '\nOK\n' in log and 'FAILED (' not in log
    return checks


def main():
    latest=ROOT/'build/controller-speed-benchmark-latest.json'
    if latest.exists() and paired.read(latest).get('phase')!='finished':
        raise RuntimeError('Existing speed benchmark needs review; nothing launched')
    assert paired.read(ROOT/'build/founding-priority-comparison-latest.json')['phase']=='finished'
    if free_commit()<3*1024**3 or shutil.disk_usage(ROOT).free<3*1024**3:
        raise RuntimeError('Insufficient memory/disk reserve')
    binary=ROOT/'dist-controller-speed-v2/Civ Auto Player.exe';checks=audit(binary)
    package=Path(paired.read(ROOT/'build/emissary-progress-candidate.json')['folder'])
    early=Path(paired.read(ROOT/'build/early-scout-starts-latest.json')['output'])/'start-01/CIVIL0.SVE'
    late=ROOT/'comparisons/learned-defense-priority-20261027T192609Z/map-01/starts/start-01/CIVIL0.SVE'
    root=ROOT/'comparisons'/('controller-speed-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'));root.mkdir()
    (root/'PROTOCOL.md').write_text('A: existing controller timing. B: 50ms ordinary screen/movement polls instead of 150ms, and remove redundant pre-check before non-Enter keys. The immediate winio.key memory/input guard remains; Enter keeps both checks. Key hold and post-key delays, multi-sample diplomacy spacing, selection blink sampling, timeout durations and native-turn limits remain shared. Both arms use the same founding-priority-v2 strategy, Surprise Attack profile and 10,000 DOSBox cycles. Two saved positions: ordinary turn-2 capital and later multi-city diplomacy position, 30 native ticks each; matching seeds within pairs, A/B and B/A order, two workers, four games. Primary: active seconds per native tick excluding load time. Reliability: exact horizon, control errors, Enter guard stops, selection retries, unverified actions and technical endings. Failed/censored pairs cannot demonstrate a speed gain. Different trajectory/input counts confound timing and must be reported; no claim that telemetry detects every missed key. No uploads, training, server changes or automatic stable promotion. Local root STOP propagates to both workers. 20-minute per-game cap and five-minute progress watchdog.\n')
    source=root/'audited-source';source.mkdir()
    for name in ('civbot.py','winio.py','expansion_trial.py','expansion_policy.py','production.py','diplomacy.py','confirmation_guard.py','paired_comparison.py','batch.py','tools/run_controller_speed_benchmark.py'):
        shutil.copyfile(ROOT/name,source/Path(name).name)
    receipt=dict(output=str(root),phase='starting',bot=str(binary),bot_sha256=paired.digest(binary),
        frozen_source_matches=checks,workers=2,games=4,turns=30,local_only=True,started=datetime.now(timezone.utc).isoformat())
    def persist():
        paired.write(latest,receipt);paired.write(root/'session.json',receipt)
    children=[];persist()
    try:
        batch.set_awake(True)
        for index,start in enumerate((early,late),1):
            folder=root/f'position-{index:02d}'
            plan=paired.prepare(folder,[start],turns=30,profile_a='surprise-attack',profile_b='surprise-attack',variant_b='fast_controller')
            if index==2:
                plan['jobs'].reverse()
                for job in plan['jobs']:job['seed']+=1000
                paired.write(folder/'plan.json',plan)
            (folder/'TELEMETRY_LOCAL_ONLY').write_text('Local controller speed benchmark. No uploads.\n')
            command=[sys.executable,str(ROOT/'paired_comparison.py'),'run','--output',str(folder),'--bot',str(binary),
                '--dosbox',str(package/'dosbox/DOSBox.exe'),'--base-config',str(package/'dosbox-base.conf'),
                '--game-dir',str(package/'game'),'--glyph-template',str(package/'comparison-glyphs.json'),
                '--background-window','--max-seconds','1200','--stall-seconds','300']
            log=(folder/'runner.log').open('w')
            child=subprocess.Popen(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
            children.append((child,log,folder))
        receipt.update(phase='running',pids=[p.pid for p,_,_ in children]);persist();print(json.dumps(receipt),flush=True)
        while any(p.poll() is None for p,_,_ in children):
            if (root/'STOP').exists():
                for _,_,folder in children:(folder/'STOP').touch()
            time.sleep(2)
        receipt.update(phase='finished',finished=datetime.now(timezone.utc).isoformat(),
            exit_codes=[p.returncode for p,_,_ in children],
            reports=[paired.read(folder/'comparison-report.json') for _,_,folder in children],
            timing=[dict(position=folder.name,runs=summarize_speed(folder)) for _,_,folder in children])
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
