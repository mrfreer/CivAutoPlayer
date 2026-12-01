"""Two local, frozen A/B routing pilots; no automatic policy promotion."""
from pathlib import Path
from datetime import datetime,timezone
import json,subprocess,sys,time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import paired_comparison as paired
import batch
starts=json.loads((ROOT/'build/defense-priority-starts-latest.json').read_text());assert len(starts['starts'])==1
package=Path(json.loads((ROOT/'build/worker-package-latest.json').read_text())['folder'])
modelsource=Path(json.loads((ROOT/'build/learned-defense-latest.json').read_text())['output'])/'model.json'
root=ROOT/'comparisons'/('learned-defense-priority-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'));root.mkdir()
binary=ROOT/'dist-learned-defense-priority-v2/Civ Auto Player.exe'
model=root/'model.json';model.write_bytes(modelsource.read_bytes())
(root/'START_PREPARATION.json').write_text(json.dumps(starts,indent=2))
(root/'PROTOCOL.md').write_text('Frozen tactical logistic model, no retraining or threshold changes. A: current empty-first, then nearest eligible weak city. B: same eligible cities and empty-first priority, then descending learned score, then distance. Preserve donor garrison checks, existing routes, purchases, production, research, campaigns and capture security. Science profile both arms. One original threatened-city save, one verified surplus Phalanx awakened through ordinary game UI in the common start; no native time, decoded city attributes, treasury or enemy strength changes. The normal UI clears one donor city flag 0x04. Equal-distance empty targets have different model ranks. Two repeated A/B pairs, with paired bot seeds 9001 and 10001, A/B and B/A execution order. The game RNG state is shared from the same save, so these are not independent maps. Two workers total, 20 native ticks per arm. Primary mechanism: changed eligible target choices and actual reinforcement arrivals. Record captured/lost cities, end population/tech/gold and technical interruptions separately. This short prepared-position pilot cannot establish a general survival or personality advantage. No uploads, training or stable package promotion.\n')
children=[]
try:
    batch.set_awake(True)
    for index in (1,2):
        row=starts['starts'][0]
        folder=root/f'map-{index:02d}'
        plan=paired.prepare(folder,[row['saved']],turns=20,profile_a='science',profile_b='science',variant_b='learned_defense_priority')
        if index==2:
            plan['jobs'].reverse()
            for job in plan['jobs']:job['seed']+=1000
            paired.write(folder/'plan.json',plan)
        (folder/'TELEMETRY_LOCAL_ONLY').write_text('Local diagnostic prepared-position comparison; no uploads or training.\n')
        command=[sys.executable,str(ROOT/'paired_comparison.py'),'run','--output',str(folder),
            '--bot',str(binary),'--dosbox',str(package/'dosbox/DOSBox.exe'),
            '--base-config',str(package/'dosbox-base.conf'),'--game-dir',str(package/'game'),
            '--glyph-template',str(package/'comparison-glyphs.json'),'--defense-model',str(model),'--background-window',
            '--max-seconds','1800','--stall-seconds','300']
        log=(folder/'runner.log').open('w');child=subprocess.Popen(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        children.append((child,log,folder))
    receipt=dict(output=str(root),phase='running',model_sha256=paired.digest(model),
        bot=str(binary),bot_sha256=paired.digest(binary),pids=[c.pid for c,_,_ in children],
        workers=2,replicas=4,native_turns=20,profile='science',local_only=True)
    paired.write(ROOT/'build/defense-priority-comparison-latest.json',receipt);print(json.dumps(receipt),flush=True)
    while any(c.poll() is None for c,_,_ in children):time.sleep(2)
    receipt.update(phase='finished',exit_codes=[c.returncode for c,_,_ in children],reports=[json.loads((p/'comparison-report.json').read_text()) for _,_,p in children])
    receipt['complete']=all(r['complete'] for r in receipt['reports']);receipt['starts_matched']=all(r['all_starts_matched'] for r in receipt['reports'])
    paired.write(ROOT/'build/defense-priority-comparison-latest.json',receipt)
    print(json.dumps(dict(complete=receipt['complete'],starts_matched=receipt['starts_matched'],exit_codes=receipt['exit_codes'])),flush=True)
finally:
    for child,log,folder in children:
        if child.poll() is None:
            (folder/'STOP').touch()
            try:child.wait(timeout=30)
            except subprocess.TimeoutExpired:child.terminate()
        log.close()
    batch.set_awake(False)
