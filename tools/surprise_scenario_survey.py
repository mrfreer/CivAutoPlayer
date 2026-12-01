"""Survey copied saved positions using read-only RAM and ordinary load-menu input."""
from pathlib import Path
from datetime import datetime,timezone
import json,os,shutil,subprocess,sys,time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.surprise_diagnostics import eligibility_report


def main():
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--start',choices=['start-02','start-03'],action='append');args=parser.parse_args()
    folder=ROOT/'build'/('surprise-scenario-survey-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    folder.mkdir()
    os.environ.update(CIVBOT_BACKGROUND_WINDOW='1',SDL_VIDEODRIVER='windib',LOCALAPPDATA=str(folder/'appdata'))
    import civbot,winio,terrain,surprise_attack
    package=Path(json.loads((ROOT/'build/city-name-fix-candidate.json').read_text())['folder'])
    source=ROOT/'comparisons/surprise-attack-city-name-fix-20261023T200050Z'
    rows=[]
    for start in (args.start or ('start-02','start-03')):
        target=folder/start;target.mkdir();civbot.LOG_DIR=str(target)
        game=target/'game';shutil.copytree(package/'game',game)
        for suffix in ('SVE','MAP'):shutil.copyfile(source/f'starts/{start}/CIVIL0.{suffix}',game/f'CIVIL0.{suffix}')
        config=target/'dosbox.conf'
        config.write_text((package/'dosbox-base.conf').read_text().split('[autoexec]')[0]+'\n[autoexec]\nmount c "'+str(game)+'"\nc:\nciv\n')
        process=None
        try:
            startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=4
            with (target/'dosbox.log').open('w') as log:
                process=subprocess.Popen([str(package/'dosbox/DOSBox.exe'),'-conf',str(config)],env=os.environ,
                    startupinfo=startup,stdout=log,stderr=log)
            hwnd=None;deadline=time.monotonic()+30
            while hwnd is None and time.monotonic()<deadline:
                hwnd=winio.find_dosbox(process.pid);time.sleep(.2)
            if not hwnd:raise RuntimeError('Owned window missing')
            winio.TARGET_HWND=hwnd
            civ=civbot.start_saved_game(hwnd)
            if not civ:raise RuntimeError('Saved loader failed')
            bot=civbot.Bot(hwnd,max_turns=1);s=bot.snap(max_age=0);me=s.civ_id(civ)
            report=eligibility_report(s,me,terrain.dist)
            report.update(start=start,me=me,civilization=civ,year=s.year,
                          civ_names={str(c):s.civ_name(c) for c in range(8)},
                          source=str(source/f'starts/{start}/CIVIL0.SVE'))
            (target/'snapshot.bin').write_bytes(s.raw)
            world=terrain.read_map(bot.state)
            if world is not None:
                (target/'terrain.bin').write_bytes(world.raw)
                report['target_neighborhood']=[dict(x=x,y=y,land=world.is_land(x,y),terrain=world.terrain(x,y),
                     occupied=any((u['x'],u['y'])==(x,y) for u in s.units()),explored=s.explored(me,x,y))
                     for y in range(32,35) for x in range(49,52)]
            bot.grab().img.save(target/'loaded.png')
            rows.append(report);print(json.dumps(report),flush=True)
            (folder/'report.json').write_text(json.dumps(rows,indent=2))
        finally:
            if process and process.poll() is None:process.terminate();process.wait(timeout=10)
    (ROOT/'build/surprise-scenario-survey-latest.json').write_text(json.dumps(dict(output=str(folder),status='complete'),indent=2))


if __name__=='__main__':main()
