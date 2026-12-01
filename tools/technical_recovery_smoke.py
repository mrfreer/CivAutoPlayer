"""Ten fresh-game turns in one isolated native worker; never starts a soak."""
from pathlib import Path
from datetime import datetime,timezone
import json,os,shutil,subprocess,sys
ROOT=Path(__file__).resolve().parents[1]
release=json.loads((ROOT/'build/worker-package-latest.json').read_text())
package=Path(release['folder'])
folder=ROOT/'build'/('technical-recovery-smoke-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
folder.mkdir();shutil.copytree(package/'game',folder/'game')
glyph=folder/'appdata/CivAutoPlayer/glyphs.json';glyph.parent.mkdir(parents=True)
shutil.copyfile(package/'comparison-glyphs.json',glyph)
environment=dict(os.environ,LOCALAPPDATA=str(folder/'appdata'),OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
command=[sys.executable,str(ROOT/'batch.py'),'--output',str(folder/'trials'),
         '--games','1','--max-attempts','1','--turns','10','--max-hours','.15',
         '--max-seconds','300','--stall-seconds','120','--split','eval','--seed','83421',
         '--difficulty','prince','--bot-profile','army-aggressive','--background-window',
         '--bot',str(package/'Civ Auto Player.exe'),'--dosbox',str(package/'dosbox/DOSBox.exe'),
         '--base-config',str(package/'dosbox-base.conf'),'--game-dir',str(folder/'game')]
(folder/'LOCAL_DIAGNOSTIC_ONLY').write_text('Native smoke test, no uploads or strategy comparison.\n')
with (folder/'supervisor.log').open('w') as log:
    result=subprocess.run(command,cwd=ROOT,env=environment,stdout=log,stderr=subprocess.STDOUT)
batch=json.loads((folder/'trials/batch.json').read_text())
report=dict(output=str(folder),exit_code=result.returncode,attempts=[dict(reason=a['reason'],outcome=a['outcome'],turns=a.get('completed_turns')) for a in batch['attempts']])
report['passed']=result.returncode==0 and len(report['attempts'])==1 and report['attempts'][0]['reason']=='turn_limit' and report['attempts'][0]['turns']==10
(ROOT/'build/technical-recovery-smoke-latest.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2));sys.exit(0 if report['passed'] else 1)
