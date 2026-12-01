"""Two ordinary early maps, paired old/new founding policies, desktop only."""
from pathlib import Path
from datetime import datetime, timezone
import json
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import batch
import gamestate
import paired_comparison as paired
from launch_attacking_12hour import free_commit


def main():
    latest = ROOT/'build/founding-priority-comparison-latest.json'
    if latest.exists() and paired.read(latest).get('phase') != 'finished':
        raise RuntimeError('Existing comparison is active or requires review; nothing launched')
    if free_commit() < 3*1024**3 or shutil.disk_usage(ROOT).free < 4*1024**3:
        raise RuntimeError('Insufficient memory or disk reserve; nothing launched')
    starts = Path(paired.read(ROOT/'build/early-scout-starts-latest.json')['output'])
    package = Path(paired.read(ROOT/'build/emissary-progress-candidate.json')['folder'])
    binary = ROOT/'dist-founding-priority/Civ Auto Player.exe'
    audit = paired.read(ROOT/'build/founding-priority-build-audit.json')
    assert audit['passed'] and paired.digest(binary) == audit['bot_sha256']
    root = ROOT/'comparisons'/('founding-priority-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    root.mkdir()
    protocol = ('A: previous founder/scout/army ordering and wonder choices. '
        'B: early_four_cities_v2; eligible founders precede optional scouts and armies, '
        'new long-project choices deferred below four cities when ordinary alternatives exist. '
        'Two unmodified saved Prince starts at native turn 2 with one city each. '
        'Surprise Attack personality in both arms; matching save/map, glyphs, build, '
        'game assets and paired bot seed. Two workers, four games, 200 elapsed native ticks '
        '(absolute tick 202); map 1 A/B, map 2 B/A. No model, uploads or stable promotion. '
        'Primary: founded cities and second-city timing; city counts at elapsed 50/100/200. '
        'Secondary: first post-start Settler, founder losses, survival, population and '
        'technical endings. Separate captures from founding using ownership/gain records. '
        'Technical failures censor the pair; do not score them as defeats. '
        'Two maps are exploratory evidence, not a reliable average effect. '
        'Each game has a 90-minute cap and five-minute native-progress watchdog. '
        'Existing invested-project protection and emissary fix shared by both arms.\n')
    (root/'PROTOCOL.md').write_text(protocol)
    source = root/'audited-source'
    source.mkdir()
    for name in ('civbot.py','production.py','expansion_policy.py','expansion_trial.py',
                 'paired_comparison.py','batch.py','tools/run_founding_priority_comparison.py'):
        shutil.copyfile(ROOT/name, source/Path(name).name)
    children = []
    receipt = dict(output=str(root),phase='starting',bot=str(binary),bot_sha256=paired.digest(binary),
        workers=2,games=4,starting_positions=2,elapsed_native_turns=200,
        profile='surprise-attack',local_only=True,started=datetime.now(timezone.utc).isoformat(),
        labels={'A':'previous expansion policy','B':'founding priority v2'})
    def persist():
        paired.write(latest,receipt)
        paired.write(root/'session.json',receipt)
    persist()
    try:
        batch.set_awake(True)
        for index in (1,2):
            start = starts/f'start-{index:02d}'
            snap = gamestate.Snapshot((start/'snapshot.bin').read_bytes())
            assert snap.native_turn == 2 and len(snap.cities(1)) == 1
            folder = root/f'map-{index:02d}'
            plan = paired.prepare(folder,[start/'CIVIL0.SVE'],turns=200,
                profile_a='surprise-attack',profile_b='surprise-attack',variant_b='founding_priority')
            if index == 2:
                plan['jobs'].reverse()
                for job in plan['jobs']:
                    job['seed'] += 1000
                paired.write(folder/'plan.json',plan)
            (folder/'TELEMETRY_LOCAL_ONLY').write_text('Local founding policy comparison. No uploads or training.\n')
            command = [sys.executable,str(ROOT/'paired_comparison.py'),'run','--output',str(folder),
                '--bot',str(binary),'--dosbox',str(package/'dosbox/DOSBox.exe'),
                '--base-config',str(package/'dosbox-base.conf'),'--game-dir',str(package/'game'),
                '--glyph-template',str(package/'comparison-glyphs.json'),'--background-window',
                '--max-seconds','5400','--stall-seconds','300']
            log = (folder/'runner.log').open('w')
            child = subprocess.Popen(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW)
            children.append((child,log,folder))
        receipt.update(phase='running',pids=[p.pid for p,_,_ in children])
        persist()
        print(json.dumps(receipt),flush=True)
        while any(p.poll() is None for p,_,_ in children):
            if (root/'STOP').exists():
                for _,_,folder in children:
                    (folder/'STOP').touch()
            time.sleep(2)
        receipt.update(phase='finished',exit_codes=[p.returncode for p,_,_ in children],
            reports=[paired.read(folder/'comparison-report.json') for _,_,folder in children],
            finished=datetime.now(timezone.utc).isoformat())
        receipt['complete'] = all(r['complete'] for r in receipt['reports'])
        receipt['starts_matched'] = all(r['all_starts_matched'] for r in receipt['reports'])
        persist()
    except BaseException as exc:
        receipt.update(phase='needs_attention',error=type(exc).__name__)
        persist()
        raise
    finally:
        for child,log,folder in children:
            if child.poll() is None:
                (folder/'STOP').touch()
                try:
                    child.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    child.terminate()
            log.close()
        batch.set_awake(False)


if __name__ == '__main__':
    main()
