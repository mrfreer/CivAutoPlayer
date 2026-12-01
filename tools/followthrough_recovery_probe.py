"""Trace native city returns in a disposable saved game; no uploads."""
from pathlib import Path
from datetime import datetime,timezone
import json,os,shutil,subprocess,sys,time,collections
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
folder=ROOT/'build'/('followthrough-recovery-probe-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'));folder.mkdir()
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
 import production,terrain
 bot.open_city(bot.grab(),'Rome');bot.want_change=False
 winio.click(hwnd,*civbot.CHANGE_BUTTON);time.sleep(.4)
 f=bot.grab();menu=production.read_menu(f)
 if not menu:raise RuntimeError('No city build menu')
 bot.select_item(f,menu[1],'Phalanx');time.sleep(.4)
 s=bot.snap(max_age=0);city=next(c for c in s.cities(1) if c['name']=='Rome');shields=city['shields']
 winio.click(hwnd,*civbot.CHANGE_BUTTON);time.sleep(.4)
 bot.force_defender.add('Rome');bot.choose_production(bot.grab());time.sleep(.3)
 f=bot.grab();fresh=bot.snap(max_age=0);after=next(c for c in fresh.cities(1) if c['name']=='Rome')
 production_ok=production.read_menu(f) is None and after['production']==city['production'] and after['shields']==shields
 if f.is_city_screen():bot.press('esc');time.sleep(.3)
 bot.press('w');time.sleep(.4)  # return from inspected city to a native active-unit viewport
 aligned=None
 for _ in range(6):
  info,fr,pos,cities,s,me,error=bot.read_unit_selection()
  if not error:
   aligned=bot.terrain_selection_position(s,me,info)
   if aligned is not None:break
  time.sleep(.2)
 world=terrain.read_map(bot.state);(folder/'snapshot.bin').write_bytes(s.raw);(folder/'terrain.bin').write_bytes(world.raw)
 bot.grab().img.save(folder/'final.png')
 result=dict(output=str(folder),engineered_fixture=True,training_allowed=False,production_confirmed=production_ok,
             terrain_position=aligned,alignment=bot.identity_terrain_alignment,passed=production_ok and aligned is not None)
 (folder/'result.json').write_text(json.dumps(result,indent=2));(ROOT/'build/followthrough-recovery-probe-latest.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
 if not result['passed']:raise RuntimeError('Native mechanism check failed')
finally:
 if process and process.poll() is None:process.terminate();process.wait(timeout=10)
