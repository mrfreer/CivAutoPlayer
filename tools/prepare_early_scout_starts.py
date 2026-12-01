"""Save two ordinary fresh-game starts through the game's own menus."""
from pathlib import Path
from datetime import datetime,timezone
import os,sys,json,shutil,subprocess,time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
folder=ROOT/'build'/('early-scout-starts-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'));folder.mkdir()
os.environ.update(CIVBOT_BACKGROUND_WINDOW='1',SDL_VIDEODRIVER='windib',LOCALAPPDATA=str(folder/'appdata'))
import civbot,winio,menus
package=Path(json.loads((ROOT/'build/worker-package-latest.json').read_text())['folder'])
glyph=folder/'appdata/CivAutoPlayer/glyphs.json';glyph.parent.mkdir(parents=True);shutil.copyfile(package/'comparison-glyphs.json',glyph)
for index in (1,2):
 target=folder/f'start-{index:02d}';target.mkdir();game=target/'game';shutil.copytree(package/'game',game)
 config=target/'dosbox.conf';config.write_text((package/'dosbox-base.conf').read_text().split('[autoexec]')[0]+'\n[autoexec]\nmount c "'+str(game)+'"\nc:\nciv\n')
 process=None
 try:
  startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=4
  with (target/'dosbox.log').open('w') as log:process=subprocess.Popen([str(package/'dosbox/DOSBox.exe'),'-conf',str(config)],startupinfo=startup,stdout=log,stderr=log)
  hwnd=None;end=time.monotonic()+30
  while hwnd is None and time.monotonic()<end:hwnd=winio.find_dosbox(process.pid);time.sleep(.2)
  assert hwnd;winio.TARGET_HWND=hwnd;civbot.LOG_DIR=str(target)
  assert civbot.start_new_game(hwnd,'prince')
  bot=civbot.Bot(hwnd,max_turns=2);bot.bot_profile='science';bot.run()
  snap=bot.snap(max_age=0);assert len(snap.cities(1))==1
  assert bot.game_menu(bot.grab(),'Save')
  for stage in range(5):
   time.sleep(.8);frame=bot.grab();path=target/f'save-stage-{stage}.png';frame.img.save(path)
   print(json.dumps(dict(start=index,stage=stage,image=str(path),rows=[(y,t) for y,_,t in menus.rows(frame)],saves=[p.name for p in game.glob('*.SVE')])),flush=True)
   if (game/'CIVIL0.SVE').exists() and (game/'CIVIL0.MAP').exists():break
   text=' '.join(t for _,_,t in menus.rows(frame))
   if 'Which drive contains your' in text and 'Save Game disk?' in text:
    bot.press('enter');continue
   command=json.loads(input())
   if command['action']=='press':bot.press(command['key'])
   elif command['action']=='select':
    hit=menus.find_text(frame,command['label'],x0=0,x1=319,y1=199)
    assert hit;bot.click_and_wait(frame,hit[1],hit[0]+3)
   elif command['action']=='click':winio.click(hwnd,command['x'],command['y'])
   else:raise RuntimeError('Stopped for unknown save screen')
  assert (game/'CIVIL0.SVE').stat().st_size==37856
  for ext in ('SVE','MAP'):shutil.copyfile(game/f'CIVIL0.{ext}',target/f'CIVIL0.{ext}')
  (target/'snapshot.bin').write_bytes(snap.raw)
  print('SAVED '+str(target),flush=True)
 finally:
  if process and process.poll() is None:process.terminate();process.wait(timeout=10)
(ROOT/'build/early-scout-starts-latest.json').write_text(json.dumps(dict(output=str(folder),ordinary_unmodified_game=True)))
print('COMPLETE '+str(folder),flush=True)
