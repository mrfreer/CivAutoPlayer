"""Two isolated, local matched-start trials, two native workers total."""
from pathlib import Path
from datetime import datetime,timezone
import json,os,sys,subprocess,time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import paired_comparison as paired
from batch import set_awake
source=Path(json.loads((ROOT/'build/early-scout-starts-latest.json').read_text())['output'])
package=Path(json.loads((ROOT/'build/worker-package-latest.json').read_text())['folder'])
folder=ROOT/'comparisons'/('monarchy-delay-15-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'));folder.mkdir()
children=[]
(folder/'PROTOCOL.md').write_text('Immediate Monarchy versus a fixed 15-turn wait from the first observed revolution opportunity. Both use Science, early scouts, identical research priority, roads, assets and seeds. Two ordinary fresh saves, 100 turns from load, two workers, AB/BA order. Affordability estimates are recorded as diagnostics but do not control either arm in this timing contrast. The waiting policy permits revolution only after its 15-turn interval. This interval is an experimental dose, not an optimal timing claim. Metrics: actual government/Anarchy, conditions before opportunity, cities, population, technology gain, newly observed Settlers, suspected upkeep losses. Randomness after matched starts can differ. No uploads, training or automatic ordinary-policy adoption.\n')

try:
 set_awake(True)
 for index in (1,2):
  trial=folder/f'map-{index:02d}'
  plan=paired.prepare(trial,[source/f'start-{index:02d}/CIVIL0.SVE'],turns=100,profile_a='science',profile_b='science',variant_b='monarchy_delay_15')
  if index==2:plan['jobs'].reverse();paired.write(trial/'plan.json',plan)
  (trial/'TELEMETRY_LOCAL_ONLY').write_text('Matched ordinary-game evaluation; no uploads, no training.\n')
  command=[sys.executable,str(ROOT/'paired_comparison.py'),'run','--output',str(trial),
   '--bot',str(ROOT/'dist-monarchy-delay-15/Civ Auto Player.exe'),'--dosbox',str(package/'dosbox/DOSBox.exe'),
   '--base-config',str(package/'dosbox-base.conf'),'--game-dir',str(package/'game'),
   '--glyph-template',str(package/'comparison-glyphs.json'),'--background-window',
   '--max-seconds','1800','--stall-seconds','180']
  log=(trial/'runner.log').open('w')
  child=subprocess.Popen(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1'),creationflags=subprocess.CREATE_NO_WINDOW)
  children.append((child,log,trial))
 receipt=dict(output=str(folder),pids=[c.pid for c,_,_ in children],profile='science',turns=100,maps=2,replicas=2,workers=2,local_only=True,
  bot_sha256=paired.digest(ROOT/'dist-monarchy-delay-15/Civ Auto Player.exe'),starts=str(source))
 paired.write(ROOT/'build/monarchy-delay-15-comparison-latest.json',receipt)
 print(json.dumps(receipt),flush=True)
 while any(c.poll() is None for c,_,_ in children):time.sleep(2)
 receipt['exit_codes']=[c.returncode for c,_,_ in children]
 receipt['reports']=[json.loads((trial/'comparison-report.json').read_text()) for _,_,trial in children]
 receipt['complete']=all(r['complete'] for r in receipt['reports'])
 receipt['all_starts_matched']=all(r['all_starts_matched'] for r in receipt['reports'])
 paired.write(ROOT/'build/monarchy-delay-15-comparison-latest.json',receipt)
 print(json.dumps(dict(complete=receipt['complete'],all_starts_matched=receipt['all_starts_matched'],exit_codes=receipt['exit_codes'])),flush=True)
finally:
 for c,log,trial in children:
  if c.poll() is None:
   (trial/'STOP').touch()
   try:c.wait(timeout=25)
   except subprocess.TimeoutExpired:c.terminate()
  log.close()
 set_awake(False)
