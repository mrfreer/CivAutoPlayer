"""Trace native city returns in a disposable saved game; no uploads."""
from pathlib import Path
from datetime import datetime,timezone
import json,os,shutil,subprocess,sys,time,collections
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
folder=ROOT/'build'/('selection-recovery-probe-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'));folder.mkdir()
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
 # Create the real city-to-map transition before injecting location failures.
 bot.open_city(bot.grab(),'Rome');bot.want_change=False;bot.press('esc');time.sleep(.5)
 original=bot.read_unit_selection
 for _ in range(8):
  info,fr,pos,cities,s,me,error=original()
  if not error and s.selected_unit_id(me) is not None:break
  time.sleep(.2)
 else:raise RuntimeError('No stable selector before recovery probe')
 before=s.units(me);selected=s.selected_unit_id(me)
 bot.identity_unstable_since=time.monotonic()-16
 bot.read_unit_selection=lambda:(info,fr,None,cities,s,me,None)
 bot.separate_unidentified_stack=lambda *a:False
 bot.handle_unit(info);time.sleep(.5)
 wait_sent=bool(getattr(bot,'identity_wait_sent',False))
 bot.read_unit_selection=original
 resolved=None
 for _ in range(8):
  ni,nf,np,nc,ns,nm,ne=original()
  if not ne and np is not None:
   bot.identity_panel=ni
   resolved=bot.active_map_pos(ns,nm,ni.type,np,nc)
   if resolved:bot.selection_acquired();break
  time.sleep(.2)
 after=bot.snap(max_age=0).units(me)
 unchanged=all(next((v for v in after if v['id']==u['id']),None)==u for u in before)
 result=dict(output=str(folder),engineered_failure=True,training_allowed=False,wait_sent=wait_sent,
  selection_before=selected,selection_after=bot.snap(max_age=0).selected_unit_id(me),
  resolved_unit=resolved,roster_unchanged=unchanged,
  passed=wait_sent and resolved is not None and unchanged)
 bot.grab().img.save(folder/'after-recovery.png')
 (folder/'result.json').write_text(json.dumps(result,indent=2));(ROOT/'build/selection-recovery-probe-latest.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
 if not result['passed']:raise RuntimeError('Native recovery verification failed')
finally:
 if process and process.poll() is None:process.terminate();process.wait(timeout=10)
