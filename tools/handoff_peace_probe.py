"""Trace native city returns in a disposable saved game; no uploads."""
from pathlib import Path
from datetime import datetime,timezone
import json,os,shutil,subprocess,sys,time,collections
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
folder=ROOT/'build'/('handoff-peace-probe-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'));folder.mkdir()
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
 import production
 visits=[]
 for index in range(4):
  if not bot.open_city(bot.grab(),'Rome'):raise RuntimeError('Find City failed visit '+str(index))
  bot.want_change=False;f=bot.grab()
  if not f.is_city_screen():
   f.img.save(folder/'wrong-scene.png');raise RuntimeError('Wrong scene after Find City')
  bot.identity_acquisition_since=time.monotonic()-100;bot.identity_wait_sent=True;bot.identity_wait_attempted=True
  bot.step()  # identified city scene must clear old acquisition time and dismiss normally
  visits.append(dict(index=index+1,timer_cleared=not hasattr(bot,'identity_acquisition_since')))
  if not visits[-1]['timer_cleared']:raise RuntimeError('Old acquisition timer survived city visit')
  time.sleep(.2)
 # Confirm the chosen production on two visits without leaving a stale menu.
 for index in range(2):
  if not bot.open_city(bot.grab(),'Rome'):raise RuntimeError('Production visit failed')
  bot.want_change=False;winio.click(hwnd,*civbot.CHANGE_BUTTON);time.sleep(.3)
  bot.force_defender.add('Rome');bot.choose_production(bot.grab());time.sleep(.3)
  if production.read_menu(bot.grab()) is not None:raise RuntimeError('Build menu stayed open')
  if bot.grab().is_city_screen():bot.press('esc');time.sleep(.2)
 result=dict(output=str(folder),diagnostic_only=True,training_allowed=False,visits=visits,production_visits=2,passed=True)
 (folder/'result.json').write_text(json.dumps(result,indent=2));(ROOT/'build/handoff-peace-probe-latest.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
finally:
 if process and process.poll() is None:process.terminate();process.wait(timeout=10)
