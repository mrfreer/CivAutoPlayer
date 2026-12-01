"""Bounded, read-only memory correlation experiment in an isolated DOSBox.

Visual/roster matches supply discovery labels, not independent ground truth.
No inferred address is installed into the gameplay controller by this tool.
"""
from pathlib import Path
from datetime import datetime,timezone
import argparse,json,os,shutil,subprocess,sys,time,types
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))


def infer(rows,folder):
    import numpy as np
    labelled=[r for r in rows if r.get('unit_id') is not None]
    if len({(r['civ'],r['unit_id']) for r in labelled})<3:
        return dict(status='insufficient_distinct_labels',candidates=[])
    data=np.stack([np.frombuffer((folder/r['memory']).read_bytes(),dtype=np.uint8) for r in labelled]).astype(np.int64)
    ids=np.array([r['unit_id'] for r in labelled]);global_ids=np.array([r['civ']*128+r['unit_id'] for r in labelled])
    candidates=[]
    for width,values in [(1,data),(2,data[:,:-1]+256*data[:,1:])]:
        for name,target in [('unit_slot',ids),('global_unit_index',global_ids)]:
            for i in np.flatnonzero(np.all(values==target[:,None],axis=0)):
                candidates.append(dict(relative_to_anchor=int(i)-65536,width=width,encoding=name))
        if width==2:
            bias=(values-global_ids[:,None]*12)%65536
            for i in np.flatnonzero(np.all(bias==bias[0],axis=0)):
                candidates.append(dict(relative_to_anchor=int(i)-65536,width=2,encoding='record_pointer_mod_65536',bias=int(bias[0,i])))
    return dict(status='discovery_only',samples=len(labelled),distinct_units=sorted({(r['civ'],r['unit_id']) for r in labelled}),candidates=candidates)


def main():
    p=argparse.ArgumentParser();p.add_argument('--start',default='start-02');p.add_argument('--turns',type=int,default=8)
    p.add_argument('--seconds',type=int,default=360);args=p.parse_args()
    source=ROOT/'comparisons/research-budget-20261022T233957Z'
    package=ROOT/'build/worker-package-20261023T025021Z/CivAutoPlayer'
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    folder=ROOT/'build'/('selection-memory-probe-'+stamp);folder.mkdir()
    os.environ.update(CIVBOT_BACKGROUND_WINDOW='1',SDL_VIDEODRIVER='windib',LOCALAPPDATA=str(folder/'appdata'))
    glyphs=folder/'appdata/CivAutoPlayer/glyphs.json';glyphs.parent.mkdir(parents=True)
    shutil.copyfile(source/'frozen-glyphs.json',glyphs)
    import civbot,gamestate,winio
    diagnostics=folder/'diagnostics';diagnostics.mkdir();civbot.LOG_DIR=str(diagnostics)
    game=folder/'game';shutil.copytree(package/'game',game,ignore=shutil.ignore_patterns('*.SVE','*.MAP'))
    for suffix in ('SVE','MAP'):shutil.copyfile(source/f'starts/{args.start}/CIVIL0.{suffix}',game/f'CIVIL0.{suffix}')
    base=(package/'dosbox-base.conf').read_text().split('[autoexec]')[0]
    config=folder/'dosbox.conf';config.write_text(base+'\n[autoexec]\nmount c "'+str(game)+'"\nc:\nciv\n')
    startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=4
    rows=[];order_checks=[];process=None;status=dict(folder=str(folder),purpose='read-only selected-unit memory discovery',start=args.start)
    (ROOT/'build/selection-memory-probe-latest.json').write_text(json.dumps(status,indent=2))
    with (folder/'dosbox.log').open('w') as doslog:
        try:
            process=subprocess.Popen([str(package/'dosbox/DOSBox.exe'),'-conf',str(config)],env=os.environ,
                startupinfo=startup,stdout=doslog,stderr=doslog)
            end=time.monotonic()+30;hwnd=None
            while time.monotonic()<end and process.poll() is None:
                hwnd=winio.find_dosbox(process.pid)
                if hwnd:break
                time.sleep(.2)
            if not hwnd:raise RuntimeError('Owned DOSBox window not found')
            winio.TARGET_HWND=hwnd
            civ=civbot.start_saved_game(hwnd)
            if not civ:raise RuntimeError('Saved loader failed')
            bot=civbot.Bot(hwnd,max_turns=args.turns)
            bot.me=bot.state.snapshot().civ_id(civ)
            bot.bot_profile='balanced';bot.city_roads_policy='early';bot.experiment_variant='control'
            bot.status_file=None;bot.stop_file=str(folder/'STOP');bot.difficulty='prince'
            deadline=time.monotonic()+args.seconds;original_stop=bot.should_stop
            bot.should_stop=lambda:time.monotonic()>=deadline or original_stop()
            original=bot.read_unit_selection
            class VisualReference:
                def __init__(self,snapshot):self.snapshot=snapshot
                def __getattr__(self,name):return getattr(self.snapshot,name)
                def selected_unit_id(self,me):return None
            def acquire(self):
                result=original();info,frames,pos,cities,s,me,error=result
                if not error and pos is not None and me is not None:
                    self.identity_panel=info
                    import unit_registry
                    old_roster=getattr(self,'unit_registry',None)
                    self.unit_registry=unit_registry.UnitRegistry()
                    u=self.active_map_pos(VisualReference(s),me,info.type,pos,cities)
                    trace=self.identity_matching or {}
                    self.unit_registry=old_roster
                    # Equivalent stacks are explicitly NOT discovery labels.
                    if u and trace.get('selected_unit_id')==u['id'] and len(rows)<100:
                        raw=gamestate.read(self.state.handle,self.state.anchor-65536,196608)
                        if raw and len(raw)==196608:
                            n=len(rows);name=f'sample-{n:03d}.bin';(folder/name).write_bytes(raw)
                            frames[-1].img.save(folder/f'sample-{n:03d}.png')
                            row=dict(index=n,civ=me,unit_id=u['id'],unit=u,panel=info.lines,year=s.year,
                                turn=len(self.turns_seen),memory=name,anchor=self.state.anchor,
                                matching=trace,label_source='existing_visual_roster_match_not_independent_ground_truth')
                            rows.append(row)
                            with (folder/'samples.jsonl').open('a') as out:out.write(json.dumps(row)+'\n')
                return result
            bot.read_unit_selection=types.MethodType(acquire,bot)
            original_act=bot.act
            def verify_order(self,info,keys):
                before=self.snap(max_age=0);me=self.my_civ(before) if before is not None else None
                uid=before.selected_unit_id(me) if before is not None and hasattr(before,'selected_unit_id') and me is not None else None
                units={u['id']:u for u in before.units(me)} if me is not None else {}
                result=original_act(info,keys)
                after=self.snap(max_age=0)
                if uid is not None and uid in units and after is not None and before.year==after.year and any(k in civbot.DIRS.values() for k in keys if isinstance(k,str)):
                    changed=[u['id'] for u in after.units(me) if u['id'] in units and
                        tuple(u[k] for k in ('x','y','moves'))!=tuple(units[u['id']][k] for k in ('x','y','moves'))]
                    if len(changed)==1:
                        selected=units[uid]
                        row=dict(predicted_id=uid,actual_changed_id=changed[0],passed=changed==[uid],turn=len(self.turns_seen),
                            same_tile_units=sum((u['x'],u['y'])==(selected['x'],selected['y']) for u in units.values()))
                        order_checks.append(row)
                        with (folder/'order-checks.jsonl').open('a') as out:out.write(json.dumps(row)+'\n')
                return result
            bot.act=types.MethodType(verify_order,bot)
            status['reason']=bot.run();status.update(infer(rows,folder))
        except Exception as exc:
            status.update(error=repr(exc));raise
        finally:
            if process and process.poll() is None:process.terminate();process.wait(timeout=10)
            status.update(sample_count=len(rows),order_checks=order_checks,finished_at=datetime.now(timezone.utc).isoformat())
            (folder/'report.json').write_text(json.dumps(status,indent=2))
            (ROOT/'build/selection-memory-probe-latest.json').write_text(json.dumps(status,indent=2))
            print(json.dumps(status,indent=2),flush=True)


if __name__=='__main__':main()
