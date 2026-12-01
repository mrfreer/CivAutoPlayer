"""Read ordinary saved games for real reinforcement-priority opportunities."""
from pathlib import Path
from datetime import datetime,timezone
import json,os,shutil,subprocess,sys,time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
root=ROOT/'build'/('defense-start-survey-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'));root.mkdir()
os.environ.update(CIVBOT_BACKGROUND_WINDOW='1',SDL_VIDEODRIVER='windib',LOCALAPPDATA=str(root/'appdata'))
import civbot,winio,experiments,learned_defense,defense_trial,paired_comparison as paired
package=Path(json.loads((ROOT/'build/worker-package-latest.json').read_text())['folder'])
model=Path(json.loads((ROOT/'build/learned-defense-latest.json').read_text())['output'])/'model.json'
advisor=learned_defense.Advisor(model);rows=[]
glyph=root/'appdata/CivAutoPlayer/glyphs.json';glyph.parent.mkdir(parents=True);shutil.copyfile(package/'comparison-glyphs.json',glyph)
sources=sorted(Path('C:/Users/David/Downloads/CIVILIZATION').glob('*.SVE'))
for index,source in enumerate(sources):
    target=root/source.stem;target.mkdir();game=target/'game';shutil.copytree(package/'game',game)
    for ext in ('SVE','MAP'):shutil.copyfile(source.with_suffix('.'+ext),game/('CIVIL0.'+ext))
    conf=target/'dosbox.conf';conf.write_text((package/'dosbox-base.conf').read_text().split('[autoexec]')[0]+'\n[autoexec]\nmount c "'+str(game)+'"\nc:\nciv\n')
    process=None
    try:
        startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=4
        with (target/'dosbox.log').open('w') as log:process=subprocess.Popen([str(package/'dosbox/DOSBox.exe'),'-conf',str(conf)],startupinfo=startup,stdout=log,stderr=log)
        hwnd=None;end=time.monotonic()+35
        while hwnd is None and time.monotonic()<end:hwnd=winio.find_dosbox(process.pid);time.sleep(.2)
        assert hwnd;winio.TARGET_HWND=hwnd;civbot.LOG_DIR=str(target)
        civ=civbot.start_saved_game(hwnd);assert civ
        bot=civbot.Bot(hwnd);snapshot=bot.snap(max_age=0);bot.me=snapshot.civ_id(civ)
        me=bot.me;own=experiments.observe_empire(snapshot,me);predictions=advisor.score(own);choices=[];donors=[]
        threats=bot.threats(snapshot,me)
        for city,near,defenders in threats:
            spare=[u for u in defenders if u['type'] in civbot.DEFENDERS]
            if len(spare)>bot.city_need(snapshot,me,city,near):
                donors.append(dict(city=city['name'],units=[dict(id=u['id'],type=u['type'],fortified=u.get('fortified'),sentry=u.get('sentry')) for u in spare]))
                candidates=[]
                for j,(other,enemies,guards) in enumerate(threats):
                    d=bot.map_dist((city['x'],city['y']),(other['x'],other['y']))
                    if other['id']!=city['id'] and d<=10 and len(guards)<bot.city_need(snapshot,me,other,enemies):
                        candidates.append(dict(key=[other['id'],other['x'],other['y']],city=other['name'],empty_priority=int(bool(guards)),distance=d,index=j))
                selected,evidence=defense_trial.choose(candidates,predictions,True)
                if selected:choices.append(dict(donor=city['name'],**evidence))
        (target/'snapshot.bin').write_bytes(snapshot.raw);(target/'observation.json').write_text(json.dumps(own,indent=2));bot.grab().img.save(target/'frame.png')
        row=dict(source=str(source),save_sha256=paired.digest(source),year=snapshot.year,native_turn=snapshot.native_turn,cities=len(own['cities']),
            threats=[dict(city=c['name'],near=len(n),defenders=len(d),need=bot.city_need(snapshot,me,c,n)) for c,n,d in threats],
            donors=donors,predictions=predictions,choices=choices,changed_choices=sum(c['changed'] for c in choices),error=None)
    except Exception as exc:row=dict(source=str(source),error=repr(exc))
    finally:
        if process and process.poll() is None:process.terminate();process.wait(timeout=10)
    rows.append(row);(root/'survey.json').write_text(json.dumps(rows,indent=2));print(json.dumps({k:v for k,v in row.items() if k not in ('predictions','threats')}),flush=True)
(ROOT/'build/defense-start-survey-latest.json').write_text(json.dumps(dict(output=str(root),rows=rows),indent=2))
