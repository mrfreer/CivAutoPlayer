"""Wake one verified surplus Phalanx through ordinary UI, then save both arms' start."""
from pathlib import Path
from datetime import datetime,timezone
import json,os,shutil,subprocess,sys,time,struct
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
root=ROOT/'build'/('defense-priority-starts-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'));root.mkdir()
os.environ.update(CIVBOT_BACKGROUND_WINDOW='1',SDL_VIDEODRIVER='windib',LOCALAPPDATA=str(root/'appdata'))
import civbot,winio,menus,paired_comparison as paired
package=Path(json.loads((ROOT/'build/worker-package-latest.json').read_text())['folder'])
glyph=root/'appdata/CivAutoPlayer/glyphs.json';glyph.parent.mkdir(parents=True);shutil.copyfile(package/'comparison-glyphs.json',glyph)
rows=[]
for slot,cityname,uid in ((7,'Coventry',28),(3,'Nicopolis',12)):
    target=root/f'start-{len(rows)+1:02d}';target.mkdir();game=target/'game';shutil.copytree(package/'game',game)
    source=Path('C:/Users/David/Downloads/CIVILIZATION')/f'CIVIL{slot}.SVE'
    for ext in ('SVE','MAP'):shutil.copyfile(source.with_suffix('.'+ext),game/('CIVIL0.'+ext))
    conf=target/'dosbox.conf';conf.write_text((package/'dosbox-base.conf').read_text().split('[autoexec]')[0]+'\n[autoexec]\nmount c "'+str(game)+'"\nc:\nciv\n')
    process=None
    try:
        startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=4
        with (target/'dosbox.log').open('w') as log:process=subprocess.Popen([str(package/'dosbox/DOSBox.exe'),'-conf',str(conf)],startupinfo=startup,stdout=log,stderr=log)
        hwnd=None;end=time.monotonic()+35
        while hwnd is None and time.monotonic()<end:hwnd=winio.find_dosbox(process.pid);time.sleep(.2)
        assert hwnd;winio.TARGET_HWND=hwnd;civbot.LOG_DIR=str(target);civ=civbot.start_saved_game(hwnd);assert civ
        bot=civbot.Bot(hwnd);before=bot.snap(max_age=0);bot.me=before.civ_id(civ)
        city=next(c for c in before.cities(bot.me) if c['name']==cityname)
        assert bot.open_city(bot.grab(),cityname)
        frame=bot.grab();assert frame.is_city_screen() and bot.match_roster_city(frame.city_roster_title(),before.cities(bot.me))['id']==city['id']
        frame.img.save(target/'before-wake.png');bot.state.confirm_city_units(city['x'],city['y']);s=bot.snap(max_age=0)
        roster=sorted((u for u in s.units(bot.me) if (u['x'],u['y'])==(city['x'],city['y'])),key=lambda u:u['id'])
        unit=next(u for u in roster if u['id']==uid);assert unit['type']=='Phalanx' and unit['fortified']
        near=next(n for c,n,d in bot.threats(s,bot.me) if c['id']==city['id'])
        assert len(bot.city_defenders(s,bot.me,city))-1>=bot.city_need(s,bot.me,city,near)
        index=roster.index(unit);assert index<8
        winio.click(hwnd,108+16*index,124);time.sleep(.5)
        after=bot.snap(max_age=0);woken=next(u for u in after.units(bot.me) if u['id']==uid)
        assert woken['type']=='Phalanx' and not woken['fortified'] and not woken['sentry']
        assert after.native_turn==before.native_turn and after.gold(bot.me)==before.gold(bot.me)
        assert after.field('cities')==before.field('cities')
        bot.grab().img.save(target/'after-wake.png');bot.press('esc');time.sleep(.4)
        assert bot.game_menu(bot.grab(),'Save')
        for stage in range(120):
            time.sleep(.6);f=bot.grab();texts=[t for _,_,t in menus.rows(f)];text=' '.join(texts)
            f.img.save(target/f'save-{stage}.png')
            print(json.dumps(dict(start=slot,stage=stage,rows=texts)),flush=True)
            saved=game/'CIVIL1.SVE';companion=game/'CIVIL1.MAP'
            if saved.exists() and saved.stat().st_size==37856 and companion.exists() and companion.stat().st_size>0:
                time.sleep(1)
                assert saved.stat().st_size==37856 and struct.unpack_from('<H',saved.read_bytes(),0)[0]==before.native_turn
                break
            if 'save in progress' in text or 'Game has been saved' in text:continue
            if 'Which drive contains your' in text:bot.press('enter')
            elif any('(EMPTY)' in t for t in texts):bot.press('down');bot.press('enter')
            else:raise RuntimeError('Unexpected save dialog; preserved screenshot')
        assert (game/'CIVIL1.SVE').exists() and (game/'CIVIL1.MAP').exists()
        assert (game/'CIVIL1.SVE').stat().st_size==37856
        final=bot.snap(max_age=0);assert final.native_turn==before.native_turn
        for ext in ('SVE','MAP'):shutil.copyfile(game/f'CIVIL1.{ext}',target/f'CIVIL0.{ext}')
        (target/'snapshot.bin').write_bytes(final.raw)
        rows.append(dict(source=str(source),source_sha256=paired.digest(source),saved=str(target/'CIVIL0.SVE'),saved_sha256=paired.digest(target/'CIVIL0.SVE'),
            unit_id=uid,unit_type='Phalanx',donor_city=cityname,native_turn=before.native_turn,year=before.year,
            preparation='one surplus fortified defender activated through verified city-roster click; ordinary Save menu',
            native_turn_unchanged=True,treasury_unchanged=True,cities_unchanged=True,live_ram_written=False))
    finally:
        if process and process.poll() is None:process.terminate();process.wait(timeout=10)
receipt=dict(output=str(root),starts=rows,diagnostic_saved_position_trial=True,fresh_game_performance_claim=False)
(ROOT/'build/defense-priority-starts-latest.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt,indent=2))
