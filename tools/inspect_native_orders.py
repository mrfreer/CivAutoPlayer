"""Trace native city returns in a disposable saved game; no uploads."""
from pathlib import Path
from datetime import datetime,timezone
import json,os,shutil,subprocess,sys,time,collections
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
folder=ROOT/'build'/('orders-inspection-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'));folder.mkdir()
os.environ.update(CIVBOT_BACKGROUND_WINDOW='1',SDL_VIDEODRIVER='windib',LOCALAPPDATA=str(folder/'appdata'))
import civbot,winio
package=Path(json.loads((ROOT/'build/all-profiles-offense-candidate.json').read_text())['folder'])
glyph=folder/'appdata/CivAutoPlayer/glyphs.json';glyph.parent.mkdir(parents=True);shutil.copyfile(package/'comparison-glyphs.json',glyph)
game=folder/'game';shutil.copytree(package/'game',game)
source=ROOT/'comparisons/surprise-attack-city-name-fix-20261023T200050Z/starts/start-02'
for suffix in ('SVE','MAP'):shutil.copyfile(source/f'CIVIL0.{suffix}',game/f'CIVIL0.{suffix}')
config=folder/'dosbox.conf';config.write_text((package/'dosbox-base.conf').read_text().split('[autoexec]')[0]+'\n[autoexec]\nmount c "'+str(game)+'"\nc:\nciv\n')
process=None
try:
 startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=4
 with (folder/'dosbox.log').open('w') as log:process=subprocess.Popen([str(package/'dosbox/DOSBox.exe'),'-conf',str(config)],startupinfo=startup,stdout=log,stderr=log)
 hwnd=None;end=time.monotonic()+30
 while hwnd is None and time.monotonic()<end:hwnd=winio.find_dosbox(process.pid);time.sleep(.2)
 if not hwnd:raise RuntimeError('Owned window missing')
 winio.TARGET_HWND=hwnd;civbot.LOG_DIR=str(folder)
 civ=civbot.start_saved_game(hwnd)
 if not civ:raise RuntimeError('Load failed')
 bot=civbot.Bot(hwnd);bot.me=1;bot.bot_profile='science'
 import menus
 bot.press('o',mods=['alt']);time.sleep(.5);f=bot.grab();f.img.save(folder/'orders.png')
 print('ORDERS',menus.rows(f,x0=80,x1=320,y0=8,y1=200),flush=True)
finally:
 if process and process.poll() is None:process.terminate();process.wait(timeout=10)
