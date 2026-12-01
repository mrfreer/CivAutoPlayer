"""Two-map, four-game local expansion pilot with a preregistered scorecard."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import batch
import gamestate
import paired_comparison as paired
from launch_attacking_12hour import free_commit
from tools.gameplay_scorecard import comparison, VERSION


def main():
    latest=ROOT/'build/gameplay-scorecard-pilot-latest.json'
    if latest.exists() and paired.read(latest).get('phase') not in ('finished','needs_attention'):
        raise RuntimeError('Existing gameplay pilot still active')
    if free_commit()<3*1024**3 or shutil.disk_usage(ROOT).free<4*1024**3:
        raise RuntimeError('Insufficient memory/disk reserve')
    release=paired.read(ROOT/'build/roster-followthrough-candidate.json')
    package=Path(release['folder']);binary=package/'Civ Auto Player.exe'
    if paired.digest(binary)!=release['bot_sha256']:
        raise RuntimeError('Verified worker binary changed')
    # Freeze every local controller/evaluator module before any children import it.
    root=ROOT/'comparisons'/('gameplay-scorecard-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    root.mkdir();controller=root/'controller';controller.mkdir()
    for path in ROOT.glob('*.py'):shutil.copy2(path,controller/path.name)
    (controller/'tools').mkdir()
    for name in ('gameplay_scorecard.py','run_gameplay_scorecard_pilot.py'):
        shutil.copy2(ROOT/'tools'/name,controller/'tools'/name)
    frozen={str(p.relative_to(controller)):paired.digest(p) for p in controller.rglob('*.py')}
    starts=Path(paired.read(ROOT/'build/early-scout-starts-latest.json')['output'])
    protocol=dict(version=VERSION,hypothesis='Early founding priority increases sustained empire size through turn 200.',
        arms={'A':'previous founder/scout/army production ordering','B':'early_four_cities_v2 founding priority'},
        profile='surprise-attack',workers=2,games=4,maps=2,horizon=200,
        primary='Sum of city counts at first periodic observations of elapsed native ticks 0..199.',
        safeguards='No lower survival; no >10% population or technology-count regression at native elapsed 100 or 200. '
                   'Both matched pairs must have higher city-turns and pass safeguards to pass this exploratory pilot.',
        missing='No interpolation. Technical/unknown/interrupted endings censor pairs. Confirmed defeat gives zero city utility '
                'from defeat tick to horizon; missing pre-defeat observations still invalidate.',
        timing='90 minute per-game cap; five-minute native-progress watchdog; normal input timing; no OCR cache or speed experiment.',
        limits='Two familiar archived ordinary maps: pilot evidence, not independent holdout or statistical proof. '
               'Same source strategy switch/build/assets/glyphs/seed within each pair; later game trajectories may diverge. '
               'No uploads, training, server updates or automatic promotion. Root STOP stops only these owned workers.',
        source_sha256=frozen,bot_sha256=release['bot_sha256'])
    paired.write(root/'protocol.json',protocol)
    (root/'TELEMETRY_LOCAL_ONLY').write_text('Local gameplay pilot. No uploads or training.\n')
    session=dict(output=str(root),phase='starting',started=datetime.now(timezone.utc).isoformat(),
        workers=2,games=4,horizon=200,bot_sha256=release['bot_sha256'],local_only=True,protocol=str(root/'protocol.json'))
    def persist():paired.write(root/'session.json',session);paired.write(latest,session)
    children=[];persist()
    try:
        batch.set_awake(True)
        for index in (1,2):
            start=starts/f'start-{index:02d}'
            snap=gamestate.Snapshot((start/'snapshot.bin').read_bytes())
            if snap.native_turn!=2 or len(snap.cities(1))!=1:
                raise RuntimeError('Need ordinary one-city native-turn-2 start')
            folder=root/f'map-{index:02d}'
            plan=paired.prepare(folder,[start/'CIVIL0.SVE'],turns=200,
                profile_a='surprise-attack',profile_b='surprise-attack',variant_b='founding_priority')
            if index==2:plan['jobs'].reverse()
            for job in plan['jobs']:job['seed']=23000+index
            paired.write(folder/'plan.json',plan)
            (folder/'TELEMETRY_LOCAL_ONLY').write_text('Local scorecard comparison. No uploads or training.\n')
            command=[sys.executable,str(controller/'paired_comparison.py'),'run','--output',str(folder),
                '--bot',str(binary),'--dosbox',str(package/'dosbox/DOSBox.exe'),
                '--base-config',str(package/'dosbox-base.conf'),'--game-dir',str(package/'game'),
                '--glyph-template',str(package/'comparison-glyphs.json'),'--background-window',
                '--max-seconds','5400','--stall-seconds','300']
            log=(folder/'runner.log').open('w')
            proc=subprocess.Popen(command,cwd=controller,stdout=log,stderr=subprocess.STDOUT,
                env=dict(os.environ,OPENBLAS_NUM_THREADS='1'),creationflags=subprocess.CREATE_NO_WINDOW)
            children.append((proc,log,folder))
        session.update(phase='running',pids=[p.pid for p,_,_ in children]);persist()
        print(json.dumps(session),flush=True)
        while any(p.poll() is None for p,_,_ in children):
            if (root/'STOP').exists() or free_commit()<512*1024**2:
                for _,_,folder in children:(folder/'STOP').touch()
            time.sleep(2)
        reports=[]
        for child,_,folder in children:
            report=comparison(folder,200);paired.write(folder/'gameplay-scorecard.json',report)
            reports.append(dict(map=folder.name,exit_code=child.returncode,**report))
        session.update(phase='finished',finished=datetime.now(timezone.utc).isoformat(),reports=reports,
            valid_pairs=sum(r['valid_pairs'] for r in reports),
            pilot_passed=all(r['pilot_passed'] and r['exit_code']==0 for r in reports))
        lines=['# Gameplay scorecard pilot','',f"Valid pairs: {session['valid_pairs']}/2. Pilot gate passed: {session['pilot_passed']}.",'',
            '| Map | Arm | Outcome | City-turns | Usable |','|---|---|---|---:|---|']
        for report in reports:
            for run in report['runs']:
                s=run['score'] or {}
                lines.append(f"| {report['map']} | {run['replica']} | {s.get('outcome','pending')} | {s.get('city_turns')} | {s.get('valid',False)} |")
        lines+=['','See each map/gameplay-scorecard.json for checkpoint population, technology, disorder, '
            'ownership evidence, safeguards and excluded results. Two-map exploratory pilot; not a general winner.',
            'All records local. No production promotion.']
        (root/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');persist()
    except BaseException as exc:
        session.update(phase='needs_attention',error=repr(exc));persist();raise
    finally:
        for proc,log,folder in children:
            if proc.poll() is None:
                (folder/'STOP').touch()
                try:proc.wait(timeout=40)
                except subprocess.TimeoutExpired:proc.terminate();proc.wait(timeout=10)
            log.close()
        batch.set_awake(False)


if __name__=='__main__':main()
