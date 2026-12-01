"""Load archived copies and inspect current campaign eligibility without playing turns."""
from pathlib import Path
from datetime import datetime, timezone
import json, os, shutil, subprocess, sys, time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))

def main():
    import paired_comparison as paired
    from launch_attacking_12hour import free_commit
    if free_commit()<2*1024**3:raise RuntimeError('Need 2 GiB commit reserve')
    root=ROOT/'comparisons'/('attack-operation-survey-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    root.mkdir()
    os.environ.update(CIVBOT_BACKGROUND_WINDOW='1',SDL_VIDEODRIVER='windib',LOCALAPPDATA=str(root/'appdata'))
    import civbot,winio
    package=Path(paired.read(ROOT/'build/roster-followthrough-candidate.json')['folder'])
    archive=ROOT/'build/defense-start-survey-20261027T190323Z'
    glyph=root/'appdata/CivAutoPlayer/glyphs.json';glyph.parent.mkdir(parents=True)
    shutil.copyfile(package/'comparison-glyphs.json',glyph)
    rows=[]
    paired.write(root/'protocol.json',dict(profile='army-aggressive',variant='control',
        sources=['CIVIL2','CIVIL3','CIVIL6','CIVIL7'],selection='Archived mid/late-game starts; no selection by future results',
        eligibility='Current planner enters assembly or march; report troops and readiness separately',
        limits='Load and read only. No treaty changes, save edits, gameplay turns, uploads or deployment.'))
    for name in ('CIVIL2','CIVIL3','CIVIL6','CIVIL7'):
        if (root/'STOP').exists():break
        if free_commit()<2*1024**3:raise RuntimeError('Memory reserve below floor')
        target=root/name;target.mkdir();game=target/'game'
        paired.copy_game_assets(package/'game',game)
        source=archive/name/'game/CIVIL0.SVE'
        for ext in ('SVE','MAP'):shutil.copyfile(source.with_suffix('.'+ext),game/('CIVIL0.'+ext))
        conf=target/'dosbox.conf'
        conf.write_text((package/'dosbox-base.conf').read_text().split('[autoexec]')[0]+'\n[autoexec]\nmount c "'+str(game)+'"\nc:\nciv\n')
        process=None
        try:
            startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=4
            with (target/'dosbox.log').open('w') as log:
                process=subprocess.Popen([str(package/'dosbox/DOSBox.exe'),'-conf',str(conf)],startupinfo=startup,stdout=log,stderr=log)
            hwnd=None;deadline=time.monotonic()+35
            while hwnd is None and time.monotonic()<deadline:
                hwnd=winio.find_dosbox(process.pid);time.sleep(.2)
            if not hwnd:raise RuntimeError('Owned DOSBox window unavailable')
            winio.TARGET_HWND=hwnd;civbot.LOG_DIR=str(target)
            civ=civbot.start_saved_game(hwnd)
            if not civ:raise RuntimeError('Saved-game loader failed')
            bot=civbot.Bot(hwnd);bot.bot_profile='army-aggressive';bot.experiment_variant='control'
            s=bot.snap(max_age=0);me=s.civ_id(civ);bot.me=me
            class Events:
                def __init__(self):self.rows=[]
                def event(self,kind,**data):self.rows.append(dict(kind=kind,**data))
            recorder=Events();bot.recorder=recorder
            bot.refresh_campaign(s,me);op=getattr(bot,'campaign',None)
            row=dict(name=name,source=str(source),save_sha256=paired.digest(source),native_turn=s.native_turn,
                cities=len(s.cities(me)),phase=op.phase if op else None,
                target=op.target if op else None,base=op.base if op else None,
                members=op.members if op else {},events=recorder.rows,
                qualified=bool(op and op.phase in ('assembly','march')),
                units=[dict(id=u['id'],type=u['type'],x=u['x'],y=u['y']) for u in s.units(me)],error=None)
            (target/'snapshot.bin').write_bytes(s.raw)
        except Exception as exc:row=dict(name=name,source=str(source),qualified=False,error=repr(exc))
        finally:
            if process and process.poll() is None:process.terminate();process.wait(timeout=10)
        rows.append(row);paired.write(root/'report.json',rows)
        paired.write(ROOT/'build/attack-operation-survey-latest.json',dict(output=str(root),phase='running',rows=rows))
        print(json.dumps(row),flush=True)
    paired.write(ROOT/'build/attack-operation-survey-latest.json',dict(output=str(root),phase='finished',rows=rows))

if __name__=='__main__':main()
