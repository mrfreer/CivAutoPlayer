"""Recover completed UI saves, then independently reload and verify them."""
from pathlib import Path
from datetime import datetime,timezone
import json,os,shutil,struct,subprocess,sys,time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
root=ROOT/'build'/('defense-priority-verified-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'));root.mkdir()
os.environ.update(CIVBOT_BACKGROUND_WINDOW='1',SDL_VIDEODRIVER='windib',LOCALAPPDATA=str(root/'appdata'))
import civbot,gamestate,winio,paired_comparison as paired
package=Path(json.loads((ROOT/'build/worker-package-latest.json').read_text())['folder'])
glyph=root/'appdata/CivAutoPlayer/glyphs.json';glyph.parent.mkdir(parents=True);shutil.copyfile(package/'comparison-glyphs.json',glyph)
inputs=[(7,28,'Coventry',ROOT/'build/defense-priority-starts-20261027T190749Z/start-01/game/CIVIL1.SVE'),
        (3,12,'Nicopolis',ROOT/'build/defense-priority-starts-20261027T191019Z/start-02/CIVIL0.SVE')]
rows=[]
for slot,uid,name,saved in inputs:
    assert saved.stat().st_size==37856 and saved.with_suffix('.MAP').stat().st_size>0
    target=root/f'start-{len(rows)+1:02d}';target.mkdir();game=target/'game';shutil.copytree(package/'game',game)
    for ext in ('SVE','MAP'):shutil.copyfile(saved.with_suffix('.'+ext),game/('CIVIL0.'+ext))
    conf=target/'dosbox.conf';conf.write_text((package/'dosbox-base.conf').read_text().split('[autoexec]')[0]+'\n[autoexec]\nmount c "'+str(game)+'"\nc:\nciv\n')
    original=gamestate.Snapshot((ROOT/f'build/defense-start-survey-20261027T190323Z/CIVIL{slot}/snapshot.bin').read_bytes())
    process=None
    try:
        startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=4
        with (target/'dosbox.log').open('w') as log:process=subprocess.Popen([str(package/'dosbox/DOSBox.exe'),'-conf',str(conf)],startupinfo=startup,stdout=log,stderr=log)
        hwnd=None;end=time.monotonic()+35
        while hwnd is None and time.monotonic()<end:hwnd=winio.find_dosbox(process.pid);time.sleep(.2)
        assert hwnd;winio.TARGET_HWND=hwnd;civbot.LOG_DIR=str(target);civ=civbot.start_saved_game(hwnd);assert civ
        bot=civbot.Bot(hwnd);snap=bot.snap(max_age=0);me=snap.civ_id(civ);bot.me=me
        (target/'loaded-snapshot.bin').write_bytes(snap.raw)
        differences=[dict(offset=i,before=a,after=b) for i,(a,b) in enumerate(zip(original.field('cities'),snap.field('cities'))) if a!=b]
        (target/'city-differences.json').write_text(json.dumps(dict(raw=differences,before=original.cities(),after=snap.cities()),indent=2))
        assert snap.native_turn==original.native_turn
        original_city=next(c for c in original.cities(me) if c['name']==name)
        # Opening the city clears an otherwise unexposed 0x04 flag in its
        # record. Permit only that observed UI change, with every decoded
        # city attribute (including resources, ownership and buildings) equal.
        assert original.cities()==snap.cities()
        assert all(d['offset']==original_city['id']*28+6 and d['before']^d['after']==4 for d in differences),differences
        fields=('treasury','advances','unit_counts','city_counts','diplomacy')
        equal={field:snap.field(field)==original.field(field) for field in fields};assert all(equal.values()),equal
        u=next(u for u in snap.units(me) if u['id']==uid)
        assert u['type']=='Phalanx' and not u['fortified'] and not u['sentry']
        city=next(c for c in snap.cities(me) if c['name']==name);assert (u['x'],u['y'])==(city['x'],city['y'])
        near=next(n for c,n,d in bot.threats(snap,me) if c['id']==city['id'])
        assert len(bot.city_defenders(snap,me,city))-1>=bot.city_need(snap,me,city,near)
        bot.grab().img.save(target/'verified-load.png');(target/'snapshot.bin').write_bytes(snap.raw)
        for ext in ('SVE','MAP'):shutil.copyfile(saved.with_suffix('.'+ext),target/('CIVIL0.'+ext))
        source=Path('C:/Users/David/Downloads/CIVILIZATION')/f'CIVIL{slot}.SVE'
        rows.append(dict(saved=str(target/'CIVIL0.SVE'),saved_sha256=paired.digest(saved),source=str(source),source_sha256=paired.digest(source),
            recovery_source=str(saved),native_turn=snap.native_turn,year=snap.year,unit_id=uid,unit_type='Phalanx',donor_city=name,
            verification='completed UI save independently reloaded; spare guard awake and donor minimum preserved',
            unchanged_fields=equal,decoded_cities_unchanged=True,ui_city_flag_changes=differences,native_turn_unchanged=True,live_ram_written=False))
        print(json.dumps(rows[-1]),flush=True)
    finally:
        if process and process.poll() is None:process.terminate();process.wait(timeout=10)
receipt=dict(output=str(root),starts=rows,diagnostic_saved_position_trial=True,fresh_game_performance_claim=False)
(ROOT/'build/defense-priority-starts-latest.json').write_text(json.dumps(receipt,indent=2));print('VERIFIED',flush=True)
