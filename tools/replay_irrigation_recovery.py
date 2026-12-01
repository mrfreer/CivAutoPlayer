"""Force one ordinary illegal irrigation command in an isolated saved game."""
from pathlib import Path
from datetime import datetime,timezone
import json,os,shutil,subprocess,sys,time,hashlib
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))


def main():
    latest=ROOT/'build/irrigation-recovery-replay-latest.json'
    if latest.exists() and json.loads(latest.read_text()).get('phase')!='finished':raise RuntimeError('Existing irrigation replay needs review')
    from launch_attacking_12hour import free_commit
    if free_commit()<2*1024**3:raise RuntimeError('Insufficient memory reserve')
    root=ROOT/'comparisons'/('irrigation-recovery-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'));root.mkdir()
    os.environ.update(CIVBOT_BACKGROUND_WINDOW='1',SDL_VIDEODRIVER='windib',LOCALAPPDATA=str(root/'appdata'))
    import civbot,winio,ocr,paired_comparison as paired,batch,terrain,workers,worker_notice
    package=Path(paired.read(ROOT/'build/unit-readiness-candidate.json')['folder'])
    private=root/'appdata/CivAutoPlayer';private.mkdir(parents=True)
    shutil.copyfile(package/'comparison-glyphs.json',private/'glyphs.json')
    ocr.DATA_DIR=str(private);ocr.GLYPH_FILE=str(private/'glyphs.json');ocr.UNKNOWN_FILE=str(private/'unknown_glyphs.json')
    ocr._glyphs=json.loads((private/'glyphs.json').read_text());ocr._unknown={}
    old=Path(paired.read(ROOT/'build/viewport-selection-comparison-latest.json')['output'])
    prior=old/'position-02/jobs/start-01-B';start=old/'position-02/starts/start-01'
    game=root/'game';paired.copy_game_assets(package/'game',game)
    shutil.copy2(Path('C:/Users/David/Downloads/CIVILIZATION/ERROR.TXT'),game/'ERROR.TXT')
    assert b'*NOWATER' in (game/'ERROR.TXT').read_bytes()
    context=paired.read(prior/'context.json');context.update(game_dir=str(game),appdata=str(root/'appdata'),
        bot_sha256=paired.digest(ROOT/'civbot.py'),glyphs_sha256=paired.digest(private/'glyphs.json'),kind='diagnostic_replay',rule='unit_readiness',variant='unit_readiness',
        game_assets_sha256=hashlib.sha256(json.dumps(paired.game_hashes(game),sort_keys=True).encode()).hexdigest())
    paired.write(root/'context.json',context)
    (root/'TELEMETRY_LOCAL_ONLY').write_text('Local functional failed-irrigation fixture. No uploads or training.\n')
    (root/'PROTOCOL.md').write_text('Fresh Prince-game source functional fixture, bot seed 10001 (world RNG uncontrolled), repaired ERROR.TXT asset, normal input timing, full identification and readiness enabled. Fixture hook redirects the freshly identified initial Settler by ordinary verified movement to nearby reachable irrigable land with no legal water source, then issues one ordinary i key to deliberately provoke NOWATER. This intentional fixture command bypasses the planner preflight solely for recovery validation; no RAM/resource/enemy edits. After that command the ordinary controller must recognize/dismiss the notice, resume normal play/founding and progress to later native turns. Limit seven ticks or eight active minutes. Not a strategy/speed comparison. Previous saved-position attempts failed fixture coverage, one because the Settler was killed before reaching the target; preserve those records. Copy, fingerprint and inspect the actual rejected screen and message asset. No automatic policy promotion.\n')
    source=root/'audited-source';source.mkdir()
    for name in ('civbot.py','worker_notice.py','terrain.py','workers.py','unit_readiness.py','paired_comparison.py','build_worker_bundle.py','tools/replay_irrigation_recovery.py'):
        shutil.copyfile(ROOT/name,source/Path(name).name)
    status=dict(output=str(root),phase='starting',source_execution=True,normal_input_timing=True,
        error_resource_sha256=paired.digest(game/'ERROR.TXT'),injected=False,turn_limit=7,local_only=True)
    def persist():paired.write(latest,status);paired.write(root/'session.json',status)
    persist();print(json.dumps(status),flush=True)
    original_plan=civbot.Bot.settler_plan;target=None;actor=None;injected=None
    def plan(self,info,pos,cities,frame):
        nonlocal target,actor,injected
        if injected:return original_plan(self,info,pos,cities,frame)
        s=self.snap(max_age=0);me=self.my_civ(s) if s else None
        uid=getattr(self,'moving_unit_id',None)
        unit=next((u for u in s.units(me) if u['id']==uid),None) if me is not None else None
        if unit is None or s.selected_unit_id(me)!=uid or unit['type']!='Settlers':return original_plan(self,info,pos,cities,frame)
        world=terrain.read_map(self.state);here=(unit['x'],unit['y'])
        if world is None:return original_plan(self,info,pos,cities,frame)
        def dry(sq):
            return (world.terrain(*sq) in (terrain.PLAINS,terrain.GRASSLAND,terrain.DESERT)
                and not world.improvements(*sq)&(terrain.CITY|terrain.IRRIGATION) and not world.water_access(*sq))
        if actor is None:
            choices=[sq for sq in terrain.reachable(world,here,3,self.route_blocks(s,me)) if dry(sq)]
            if not choices:return original_plan(self,info,pos,cities,frame)
            target=min(choices,key=lambda sq:(terrain.dist(here,sq),sq));actor=uid
            status.update(actor=actor,target=target);persist()
        if actor!=uid:return original_plan(self,info,pos,cities,frame)
        if here!=target:return self.march_keys(here,target,pos,cities,frame)
        if not dry(here):raise RuntimeError('Fixture tile no longer rejects irrigation')
        current=self.grab();fresh=self.snap(max_age=0)
        if fresh.selected_unit_id(me)!=uid or civbot.UnitInfo(current.panel_lines()).key()!=info.key():return []
        self.worker_order_pending=dict(unit_id=uid,job='irrigate',location=here,civ=me,
            native_turn=fresh.native_turn,issued=time.monotonic())
        current.img.save(root/'before-illegal-irrigation.png')
        self.press('i');time.sleep(.3)
        rejected=self.grab();rejected.img.save(root/'illegal-irrigation-response.png')
        injected=dict(unit_id=uid,location=here,native_turn=fresh.native_turn,
            water_access=False,header=worker_notice.signature(rejected),popup=rejected.has_popup())
        status.update(injected=True,injection=injected);persist()
        if self.recorder:self.recorder.event('fixture_illegal_irrigation',**injected)
        return []  # existing act() popup/ID checks prevent follow-on unit orders
    civbot.Bot.settler_plan=plan
    original_run=civbot.Bot.run;original_stop=civbot.Bot.should_stop;deadline=None
    def run(self):
        nonlocal deadline
        deadline=time.monotonic()+480
        return original_run(self)
    civbot.Bot.run=run
    civbot.Bot.should_stop=lambda self:bool(deadline and time.monotonic()>=deadline) or original_stop(self)
    config=root/'dosbox.conf';config.write_text((package/'dosbox-base.conf').read_text().split('[autoexec]')[0]+'\n[autoexec]\nmount c "'+str(game)+'"\nc:\nciv\n')
    process=None
    try:
        batch.set_awake(True)
        startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=4
        with (root/'dosbox.log').open('w') as log:process=subprocess.Popen([str(package/'dosbox/DOSBox.exe'),'-conf',str(config)],startupinfo=startup,stdout=log,stderr=log)
        end=time.monotonic()+30
        while winio.find_dosbox(process.pid) is None and time.monotonic()<end:time.sleep(.2)
        status.update(phase='running',dosbox_pid=process.pid);persist()
        sys.argv=[str(ROOT/'civbot.py'),'--dosbox-pid',str(process.pid),'--new-game','prince',
            '--bot-profile','surprise-attack','--seed','10001','--split','eval','--start-id','fresh-irrigation-fixture',
            '--turns','7','--no-wait','--runs-dir',str(root/'episodes'),'--difficulty','prince',
            '--stop-file',str(root/'STOP'),'--status-file',str(root/'status.json'),'--label','forced-illegal-irrigation-recovery']
        civbot.main()
        summarypath=next((root/'episodes').glob('*/summary.json'));summary=paired.read(summarypath)
        events=[json.loads(line) for line in (summarypath.parent/'events.jsonl').read_text().splitlines()]
        clocks=[e for e in events if e['type']=='game_clock'];recoveries=[e for e in events if e['type']=='worker_notice_recovered']
        fixture_index=next((i for i,e in enumerate(events) if e['type']=='fixture_illegal_irrigation'),None)
        first_after=next((e for e in events[fixture_index+1:] if e['type']=='input_sent'),None) if fixture_index is not None else None
        normal_popup_ack=bool(injected and injected['popup'] and first_after and first_after['key']=='enter' and first_after.get('purpose')=='handle_popup')
        final_tick=clocks[-1]['native_turn'] if clocks else None
        status.update(phase='finished',reason=summary['reason'],completed_turns=summary.get('completed_turns'),
            recoveries=recoveries,normal_popup_ack=normal_popup_ack,first_input_after_rejection=first_after,native_turn_final=final_tick,
            control_errors=sum(e['type']=='control_error' for e in events),
            passed=bool(injected and (recoveries or normal_popup_ack) and final_tick>injected['native_turn'] and summary['reason']=='turn_limit'),
            finished=datetime.now(timezone.utc).isoformat());persist()
    except BaseException as exc:
        status.update(phase='needs_attention',error=repr(exc));persist();raise
    finally:
        if process and process.poll() is None:process.terminate();process.wait(timeout=10)
        batch.set_awake(False);persist();print(json.dumps(status),flush=True)


if __name__=='__main__':main()
