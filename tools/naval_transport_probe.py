"""Native loading/unloading mechanism in a disposable, logged save fixture."""
from pathlib import Path
from datetime import datetime,timezone
import json,os,shutil,struct,subprocess,sys,time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))


def main():
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--ship',choices=['Trireme','Sail','Frigate','Transport'],default='Trireme');args=parser.parse_args()
    folder=ROOT/'build'/('naval-transport-probe-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'));folder.mkdir()
    os.environ.update(CIVBOT_BACKGROUND_WINDOW='1',SDL_VIDEODRIVER='windib',LOCALAPPDATA=str(folder/'appdata'))
    import civbot,winio,gamestate,terrain,naval_exploration as sea
    package=Path(json.loads((ROOT/'build/technical-recovery-candidate.json').read_text())['folder'])
    survey=Path(json.loads((ROOT/'build/surprise-scenario-survey-latest.json').read_text())['output'])/'start-02'
    frozen=gamestate.Snapshot((survey/'snapshot.bin').read_bytes());world=terrain.WorldMap((survey/'terrain.bin').read_bytes())
    source=ROOT/'comparisons/surprise-attack-city-name-fix-20261023T200050Z/starts/start-02'
    original=(source/'CIVIL0.SVE').read_bytes();fixture=bytearray(original)
    table=frozen.field('units');offset=original.find(table)
    assert offset>=0 and original.find(table,offset+1)<0
    occupied={(u['x'],u['y']) for u in frozen.units() if u['civ']!=1}|{(c['x'],c['y']) for c in frozen.cities() if c['owner']!=1}
    choices=[]
    for c in frozen.cities(1):
        if not c['coastal']:continue
        for water,direction in sea.neighbors((c['x'],c['y'])):
            if water in occupied or world.is_land(*water) or not frozen.explored(1,*water):continue
            landing=next((n for n,_ in sea.neighbors(water) if n not in occupied and n!=(c['x'],c['y'])
                         and frozen.explored(1,*n) and world.is_land(*n)),None)
            if landing:choices.append((c,water,direction,landing))
    choices.sort(key=lambda c:abs(c[2][0])+abs(c[2][1]))
    city,water,direction,landing=choices[0];port=(city['x'],city['y']);hull_id=12;scout_id=16
    initial_water=next(n for n,_ in sea.neighbors(water) if n not in occupied and n!=port
                       and not world.is_land(*n) and frozen.explored(1,*n))
    kinds={frozen.unit_type(k)['name']:k for k in range(28)};patches=[]
    for u in frozen.units(1):
        at=offset+(128+u['id'])*12
        before=fixture[at];fixture[at]=(fixture[at]&0x20)|8
        patches.append(dict(unit_id=u['id'],field='fixture_only_park_other_units',before=before,after=fixture[at]))
    for uid,kind in ((hull_id,args.ship),(scout_id,'Militia')):
        at=offset+(128+uid)*12;before=fixture[at:at+12].hex()
        fixture[at]=0 if uid==hull_id else 8;fixture[at+1:at+3]=bytes(initial_water if uid==hull_id else port);fixture[at+3]=kinds[kind]
        fixture[at+4]=sea.SHIPS[args.ship]['moves']*3 if uid==hull_id else 3
        fixture[at+11]=city['id']
        patches.append(dict(unit_id=uid,before=before,after=fixture[at:at+12].hex()))
    fixture[offset+128*12]=0;fixture[offset+128*12+4]=3
    game=folder/'game';shutil.copytree(package/'game',game)
    (game/'CIVIL0.SVE').write_bytes(fixture);shutil.copyfile(source/'CIVIL0.MAP',game/'CIVIL0.MAP')
    config=folder/'dosbox.conf';config.write_text((package/'dosbox-base.conf').read_text().split('[autoexec]')[0]+'\n[autoexec]\nmount c "'+str(game)+'"\nc:\nciv\n')
    protocol=dict(engineered_fixture=True,training_allowed=False,performance_evidence=False,ship=args.ship,
                  port=port,water=water,landing=landing,save_edits=patches)
    (folder/'protocol.json').write_text(json.dumps(protocol,indent=2));process=None
    try:
        startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=4
        with (folder/'dosbox.log').open('w') as log:process=subprocess.Popen([str(package/'dosbox/DOSBox.exe'),'-conf',str(config)],env=os.environ,startupinfo=startup,stdout=log,stderr=log)
        hwnd=None;end=time.monotonic()+30
        while hwnd is None and time.monotonic()<end:hwnd=winio.find_dosbox(process.pid);time.sleep(.2)
        if not hwnd:raise RuntimeError('No owned window')
        winio.TARGET_HWND=hwnd;civbot.LOG_DIR=str(folder)
        civ=civbot.start_saved_game(hwnd)
        if not civ:raise RuntimeError('Load failed')
        bot=civbot.Bot(hwnd);bot.me=1;bot.scout_ids={scout_id}
        def select(uid):
            if uid==scout_id:
                if not bot.open_city(bot.grab(),city['name']):raise RuntimeError('Open failed')
                bot.want_change=False;f=bot.grab()
                if not f.is_city_screen() or bot.match_roster_city(f.city_roster_title(),bot.snap(max_age=0).cities(1))['id']!=city['id']:raise RuntimeError('Wrong city')
                bot.state.confirm_city_units(*port);s=bot.snap(max_age=0)
                roster=sorted((u for u in s.units(1) if (u['x'],u['y'])==port),key=lambda u:u['id'])
                i=next(i for i,u in enumerate(roster[:8]) if u['id']==uid)
                winio.click(hwnd,108+16*i,124);time.sleep(.3);bot.press('esc');time.sleep(.3)
            for _ in range(12):
                s=bot.snap(max_age=0)
                f=bot.grab()
                expected=args.ship if uid==hull_id else 'Militia'
                if s.selected_unit_id(1)==uid and civbot.UnitInfo(f.panel_lines()).type==expected:
                    time.sleep(.3);return s
                if f.is_map_view() and not f.has_popup() and civbot.UnitInfo(f.panel_lines()).valid:bot.press('w')
                time.sleep(.15)
            bot.grab().img.save(folder/f'select-{uid}-failed.png')
            raise RuntimeError('Roster did not select requested slot')
        select(hull_id)
        warm=((water[0]-initial_water[0]+40)%80-40,water[1]-initial_water[1])
        bot.press(civbot.DIRS[warm]);time.sleep(.4)
        select(scout_id);bot.grab().img.save(folder/'before-board.png');bot.press(civbot.DIRS[direction]);time.sleep(.7)
        bot.grab().img.save(folder/'after-board.png')
        s=bot.snap(max_age=0)
        print('AFTER_BOARDING',json.dumps([u for u in s.units(1) if u['id'] in (hull_id,scout_id)]),flush=True)
        s=select(hull_id)
        print('BEFORE_DEPARTURE',json.dumps([u for u in s.units(1) if u['id'] in (hull_id,scout_id)]),flush=True)
        bot.grab().img.save(folder/'selected-ship.png')
        nextwater=next(n for n,_ in sea.neighbors(water) if n not in occupied and n!=water
                       and not world.is_land(*n) and frozen.explored(1,*n) and any(world.is_land(*k) and k not in occupied and k not in {(c['x'],c['y']) for c in frozen.cities()} for k,_ in sea.neighbors(n)))
        landing=next(k for k,_ in sea.neighbors(nextwater) if world.is_land(*k) and k not in occupied and k not in {(c['x'],c['y']) for c in frozen.cities()} and frozen.explored(1,*k))
        direction=((nextwater[0]-water[0]+40)%80-40,nextwater[1]-water[1]);water=nextwater
        bot.press(civbot.DIRS[direction]);time.sleep(.5)
        s=bot.snap(max_age=0);ship=next(u for u in s.units(1) if u['id']==hull_id);scout=next(u for u in s.units(1) if u['id']==scout_id)
        boarded=(ship['x'],ship['y'])==water and (scout['x'],scout['y'])==water and scout['sentry']
        bot.grab().img.save(folder/'boarded.png')
        (folder/'boarding-state.json').write_text(json.dumps(dict(ship=ship,scout=scout,selected=s.selected_unit_id(1),panel=bot.grab().panel_lines()),indent=2))
        if not boarded:raise RuntimeError('Passenger did not follow departing ship')
        bot.press('u');time.sleep(.5);f=bot.grab();f.img.save(folder/'unload.png')
        s=bot.snap(max_age=0)
        activated=s.selected_unit_id(1)==scout_id
        result=dict(output=str(folder),**protocol,boarded_verified=boarded,unload_selected_scout=activated,
                    selected_id=s.selected_unit_id(1),panel=f.panel_lines(),carried_to=water,landed_at=landing)
        if activated:
            step=((landing[0]-water[0]+40)%80-40,landing[1]-water[1])
            bot.press(civbot.DIRS[step]);time.sleep(.4);s=bot.snap(max_age=0)
            scout=next(u for u in s.units(1) if u['id']==scout_id)
            result['landed_verified']=(scout['x'],scout['y'])==landing
            bot.grab().img.save(folder/'landed.png')
        (folder/'result.json').write_text(json.dumps(result,indent=2));(ROOT/'build/naval-transport-probe-latest.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
    finally:
        if process and process.poll() is None:process.terminate();process.wait(timeout=10)

if __name__=='__main__':main()
