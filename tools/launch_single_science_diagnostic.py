"""Launch one local science game, without restarts, for crash investigation."""
from pathlib import Path
from datetime import datetime,timedelta,timezone
import hashlib,json,os,shutil,subprocess,sys
ROOT=Path(__file__).resolve().parents[1]
receipt=json.loads((ROOT/'build/all-profiles-offense-candidate.json').read_text())
package=Path(receipt['folder']);bot=package/'Civ Auto Player.exe'
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert sha(bot)==receipt['bot_sha256']
for name,digest in json.loads((package/'package-manifest.json').read_text())['sha256'].items():
    assert sha(package/name)==digest,name
assert shutil.disk_usage(ROOT).free>2*1024**3
now=datetime.now(timezone.utc)
folder=ROOT/'batches'/('single-science-diagnostic-'+now.strftime('%Y%m%dT%H%M%SZ'))
folder.mkdir();shutil.copytree(package/'game',folder/'game')
assert not list((folder/'game').glob('*.SVE'))
glyph=folder/'appdata/CivAutoPlayer/glyphs.json';glyph.parent.mkdir(parents=True)
shutil.copyfile(package/'comparison-glyphs.json',glyph)
environment=dict(os.environ,LOCALAPPDATA=str(folder/'appdata'),OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
command=[sys.executable,str(ROOT/'batch.py'),'--output',str(folder/'trials'),
         '--games','1','--max-attempts','1','--turns','500','--max-hours','1',
         '--max-seconds','3600','--stall-seconds','180','--keep-awake',
         '--split','eval','--seed','120000','--difficulty','prince',
         '--bot-profile','science','--background-window',
         '--bot',str(bot),'--dosbox',str(package/'dosbox/DOSBox.exe'),
         '--base-config',str(package/'dosbox-base.conf'),'--game-dir',str(folder/'game')]
(folder/'TELEMETRY_LOCAL_ONLY').write_text('One local diagnostic game; no uploads, no automatic restarts.\n')
with (folder/'supervisor.log').open('w') as log:
    process=subprocess.Popen(command,cwd=ROOT,env=environment,stdout=log,stderr=subprocess.STDOUT,
                             creationflags=subprocess.CREATE_NO_WINDOW)
session=dict(output=str(folder),started=now.isoformat(),latest_stop_local=(now+timedelta(hours=1)).astimezone().isoformat(),
             pid=process.pid,profile='science',workers=1,max_attempts=1,max_turns=500,max_hours=1,
             package_version=receipt['version'],bot_sha256=receipt['bot_sha256'],
             local_only=True,split='eval',restart=False,command=command,
             note='Fresh-map diagnostic; seed does not establish an identical world to an earlier failed game.')
for path in (folder/'session.json',ROOT/'build/single-science-diagnostic-session.json'):
    path.write_text(json.dumps(session,indent=2))
shutil.copyfile(ROOT/'batch.py',folder/'batch-source.py')
print(json.dumps(session,indent=2))
