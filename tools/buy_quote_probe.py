"""Inspect the real city Buy quote in a disposable save; never confirm a purchase."""
from pathlib import Path
from datetime import datetime,timezone
import json,os,shutil,subprocess,sys,time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))

def main():
    folder=ROOT/'build'/('buy-quote-probe-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'));folder.mkdir()
    os.environ.update(CIVBOT_BACKGROUND_WINDOW='1',SDL_VIDEODRIVER='windib',LOCALAPPDATA=str(folder/'appdata'))
    import civbot,winio,menus,production
    package=Path(json.loads((ROOT/'build/city-name-fix-candidate.json').read_text())['folder'])
    source=ROOT/'comparisons/surprise-attack-city-name-fix-20261023T200050Z/starts/start-02'
    game=folder/'game';shutil.copytree(package/'game',game)
    for suffix in ('SVE','MAP'):shutil.copyfile(source/f'CIVIL0.{suffix}',game/f'CIVIL0.{suffix}')
    if os.environ.get('PROBE_GOLD') is not None:
        import gamestate,struct
        survey=json.loads((ROOT/'build/surprise-scenario-survey-latest.json').read_text())
        frozen=gamestate.Snapshot((Path(survey['output'])/'start-02/snapshot.bin').read_bytes())
        original=(game/'CIVIL0.SVE').read_bytes();table=frozen.field('treasury');offset=original.find(table)
        if offset<0 or original.find(table,offset+1)>=0:raise ValueError('Treasury fixture not unique')
        changed=bytearray(original);struct.pack_into('<h',changed,offset+2,int(os.environ['PROBE_GOLD']))
        (game/'CIVIL0.SVE').write_bytes(changed)
        (folder/'fixture-patch.json').write_text(json.dumps(dict(field='Roman treasury',offset=offset+2,value=int(os.environ['PROBE_GOLD']),diagnostic_only=True)))
    civbot.LOG_DIR=str(folder);config=folder/'dosbox.conf'
    config.write_text((package/'dosbox-base.conf').read_text().split('[autoexec]')[0]+'\n[autoexec]\nmount c "'+str(game)+'"\nc:\nciv\n')
    process=None
    try:
        startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=4
        with (folder/'dosbox.log').open('w') as log:process=subprocess.Popen([str(package/'dosbox/DOSBox.exe'),'-conf',str(config)],env=os.environ,startupinfo=startup,stdout=log,stderr=log)
        hwnd=None;end=time.monotonic()+30
        while hwnd is None and time.monotonic()<end:hwnd=winio.find_dosbox(process.pid);time.sleep(.2)
        if not hwnd:raise RuntimeError('Window missing')
        winio.TARGET_HWND=hwnd;civ=civbot.start_saved_game(hwnd)
        if not civ:raise RuntimeError('Load failed')
        bot=civbot.Bot(hwnd);s=bot.snap(max_age=0);bot.me=s.civ_id(civ)
        city=s.cities(bot.me)[int(os.environ.get('PROBE_CITY','0'))]
        print(json.dumps([dict(name=c['name'],shields=c['shields']) for c in s.cities(bot.me)]),flush=True)
        if not bot.open_city(bot.grab(),city['name']):raise RuntimeError('City open failed')
        f=bot.grab();f.img.save(folder/'city.png')
        if not f.is_city_screen():raise RuntimeError('Not a city screen')
        if os.environ.get('PROBE_PURCHASE')=='1':
            class Recorder:
                def event(self,kind,**data):print(json.dumps(dict(kind=kind,**data)),flush=True)
            bot.recorder=Recorder()
            before=bot.snap(max_age=0).gold(bot.me)
            bot.buy_security_defender(f,city,bot.me)
            after=bot.snap(max_age=0).gold(bot.me)
            report=dict(output=str(folder),city=city['name'],gold_before=before,gold_after=after,engineered_fixture=True)
            (folder/'report.json').write_text(json.dumps(report,indent=2));(ROOT/'build/buy-purchase-probe-latest.json').write_text(json.dumps(report,indent=2))
            print(json.dumps(report),flush=True)
            return
        winio.click(hwnd,*civbot.CHANGE_BUTTON);time.sleep(.5)
        f=bot.grab();menu=production.read_menu(f)
        if not menu:raise RuntimeError('No production menu')
        defender=production.best_defender([r[0] for r in menu[1]])
        if not defender:raise RuntimeError('No defender')
        bot.select_item(f,menu[1],defender);time.sleep(.3)
        f=bot.grab();f.img.save(folder/'before-buy.png')
        if not f.is_city_screen():raise RuntimeError('Not back in city')
        winio.click(hwnd,302,110);time.sleep(.5)
        quote=bot.grab();quote.img.save(folder/'quote.png')
        report=dict(output=str(folder),city=city['name'],defender=defender,gold=bot.snap(max_age=0).gold(bot.me),
                    black=[(y,t) for y,_,t in menus.rows(quote)],white=[(y,t) for y,_,t in menus.rows(quote,ink=(235,235,235))])
        (folder/'report.json').write_text(json.dumps(report,indent=2));(ROOT/'build/buy-quote-probe-latest.json').write_text(json.dumps(report,indent=2))
        bot.press('esc')
        print(json.dumps(report,indent=2))
    finally:
        if process and process.poll() is None:process.terminate();process.wait(timeout=10)

if __name__=='__main__':main()
