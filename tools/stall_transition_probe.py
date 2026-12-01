"""Trace native city returns in a disposable saved game; no uploads."""
from pathlib import Path
from datetime import datetime,timezone
import json,os,shutil,subprocess,sys,time,collections
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
folder=ROOT/'build'/('stall-transition-probe-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'));folder.mkdir()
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
 calls=collections.Counter();history=collections.deque(maxlen=30);last_input=[time.monotonic()]
 original=bot.press
 def press(*a,**kw):
  original(*a,**kw);last_input[0]=time.monotonic()
 bot.press=press
 def profile(frame,event,arg):
  if event=='return' and Path(frame.f_code.co_filename).name in ('civbot.py','exploration_director.py','city_security.py'):
   calls[frame.f_code.co_name]+=1
   if frame.f_code.co_name=='read_unit_selection':history.append(dict(reason=arg[-1],panel=arg[0].lines,position=arg[2]))
 sys.setprofile(profile);deadline=time.monotonic()+240;reason='time_limit'
 while time.monotonic()<deadline and len(bot.turns_seen)<20:
  bot.step()
  if time.monotonic()-last_input[0]>12:
   reason='silent_loop';break
 sys.setprofile(None)
 bot.grab().img.save(folder/'final.png');snap=bot.snap(max_age=0)
 result=dict(output=str(folder),reason=reason,turns=len(bot.turns_seen),calls=dict(calls),history=list(history),
  selection=snap.selected_unit_id(1),units=snap.units(1),panel=bot.grab().panel_lines())
 (folder/'result.json').write_text(json.dumps(result,indent=2));(ROOT/'build/stall-transition-probe-latest.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
except civbot.BotStop as exc:
 print('BOTSTOP',exc.reason,flush=True);raise
finally:
 sys.setprofile(None)
 if process and process.poll() is None:process.terminate();process.wait(timeout=10)
