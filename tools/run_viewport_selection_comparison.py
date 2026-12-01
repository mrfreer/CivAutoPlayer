"""Matched local experiment: reuse verified alignment across fresh unit IDs."""
from pathlib import Path
from datetime import datetime,timezone
import json,shutil,subprocess,sys,time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import batch
import paired_comparison as paired
from launch_attacking_12hour import free_commit
from tools.run_quick_selection_comparison import audit,summaries


def main():
    latest=ROOT/'build/viewport-selection-comparison-latest.json'
    if latest.exists() and paired.read(latest).get('phase')!='finished':raise RuntimeError('Existing viewport comparison requires review')
    assert paired.read(ROOT/'build/quick-selection-comparison-latest.json')['phase']=='finished'
    assert paired.read(ROOT/'build/controller-speed-benchmark-latest.json')['phase']=='finished'
    if free_commit()<3*1024**3 or shutil.disk_usage(ROOT).free<3*1024**3:raise RuntimeError('Insufficient memory/disk reserve')
    binary=ROOT/'dist-viewport-selection/Civ Auto Player.exe'
    checks=audit(binary,'viewport-selection-full-tests.log')
    package=Path(paired.read(ROOT/'build/emissary-progress-candidate.json')['folder'])
    early=Path(paired.read(ROOT/'build/early-scout-starts-latest.json')['output'])/'start-01/CIVIL0.SVE'
    late=ROOT/'comparisons/learned-defense-priority-20261027T192609Z/map-01/starts/start-01/CIVIL0.SVE'
    root=ROOT/'comparisons'/('viewport-selection-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'));root.mkdir()
    (root/'PROTOCOL.md').write_text('A: existing full identification bursts. B: verified_viewport_reuse_v2, permitting the selected unit to change while retaining a previously verified textured viewport alignment. Always decode the current exact civilization/selected ID, type, home, movement and eligibility from fresh memory and matching panel; never transfer the previous unit identity by appearance. Two fresh screen/memory samples must agree, and the immediate input guard checks the newly selected exact ID and identity roster before sending an order. Same ten-second expiry, same-native-turn limit, unchanged unit identity roster/city anchors and fallback rules as the previous single-unit lease. No extension of lease lifetime on quick hits. Dialogs, ambiguous alignment, panning, unreadable selectors, out-of-view units or disagreement clear the lease and use the existing full burst. Both arms share normal 150ms input polling, unchanged key holds, native-turn limits, Enter safeguards, Surprise Attack personality, founding-priority-v2 and 10,000 DOSBox cycles. Two ordinary saved positions: turn-2 capital for 30 native ticks, later multi-city position for 10; four games, two workers; paired saves/maps/seeds/glyphs/build; early A/B and later B/A order. Primary: active seconds per native tick, full bursts and cross-unit quick verifications. Secondary: fallback reasons, exact horizons, input rejections, retries, control errors and unverified actions. Zero rejection events is not independent proof of zero wrong-unit actions. Failed pairs are censored, differing action counts/trajectories confound speed attribution, and few hits limit conclusions. Local-only, no uploads/training/server changes/automatic release promotion. Twenty-minute cap per game, five-minute progress watchdog, root STOP propagates to workers.\n')
    source=root/'audited-source';source.mkdir()
    for name in ('civbot.py','quick_selection.py','unit_registry.py','unit_selection.py','expansion_trial.py','production.py','expansion_policy.py','winio.py','batch.py','paired_comparison.py','tools/run_viewport_selection_comparison.py','tools/run_quick_selection_comparison.py','tools/run_controller_speed_benchmark.py'):
        shutil.copyfile(ROOT/name,source/Path(name).name)
    receipt=dict(output=str(root),phase='starting',bot=str(binary),bot_sha256=paired.digest(binary),audit=checks,
        workers=2,games=4,turns_by_position=[30,10],normal_input_timing=True,
        policy='verified_viewport_reuse_v2',local_only=True,started=datetime.now(timezone.utc).isoformat())
    def persist():paired.write(latest,receipt);paired.write(root/'session.json',receipt)
    children=[];persist()
    try:
        batch.set_awake(True)
        for index,(start,ticks) in enumerate(((early,30),(late,10)),1):
            folder=root/f'position-{index:02d}'
            plan=paired.prepare(folder,[start],turns=ticks,profile_a='surprise-attack',profile_b='surprise-attack',variant_b='viewport_selection')
            if index==2:
                plan['jobs'].reverse()
                for job in plan['jobs']:job['seed']+=1000
                paired.write(folder/'plan.json',plan)
            (folder/'TELEMETRY_LOCAL_ONLY').write_text('Local cross-unit viewport comparison. No uploads or training.\n')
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
            exit_codes=[p.returncode for p,_,_ in children],reports=[paired.read(folder/'comparison-report.json') for _,_,folder in children],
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
