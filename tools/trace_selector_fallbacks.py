"""Bounded read-only selector diagnostics; gameplay and rejection rules unchanged."""
from pathlib import Path
from datetime import datetime,timezone
from collections import Counter,defaultdict,deque
import json,os,shutil,subprocess,sys,time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))


def saved_audit():
    old=json.loads((ROOT/'build/viewport-selection-comparison-latest.json').read_text())
    cases=[]
    for path in Path(old['output']).glob('position-*/jobs/*/attempt/episodes/*/events.jsonl'):
        events=[json.loads(line) for line in path.read_text().splitlines()]
        for i,event in enumerate(events):
            if event['type']!='selection_quick_fallback' or event['reason']!='selected_unit_unreadable':continue
            previous=next((e for e in reversed(events[:i]) if e['type']=='input_sent'),None)
            following=events[i+1:i+9]
            cases.append(dict(episode=str(path.parent),sequence=event['sequence'],turn=event['turn'],time=event['time'],
                previous_input=previous,next_events=[dict(type=e['type'],reason=e.get('reason'),native_turn=e.get('native_turn')) for e in following],
                following_clock_in_eight_events=any(e['type']=='game_clock' for e in following)))
    result=dict(cases=cases,total=len(cases),following_clock_in_eight_events=sum(c['following_clock_in_eight_events'] for c in cases),
        limitation='Original fallback events do not include selector bytes; event ordering alone cannot establish rejection cause.')
    (ROOT/'build/selector-fallback-saved-audit.json').write_text(json.dumps(result,indent=2))
    return old,result


def main():
    latest=ROOT/'build/selector-trace-latest.json'
    if latest.exists() and json.loads(latest.read_text()).get('phase')!='finished':raise RuntimeError('Existing diagnostic replay requires review')
    old,saved=saved_audit()
    assert old['phase']=='finished'
    from launch_attacking_12hour import free_commit
    if free_commit()<2*1024**3 or shutil.disk_usage(ROOT).free<2*1024**3:
        raise RuntimeError('Insufficient memory/disk reserve; nothing launched')
    root=ROOT/'comparisons'/('selector-trace-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'));root.mkdir()
    os.environ.update(CIVBOT_BACKGROUND_WINDOW='1',SDL_VIDEODRIVER='windib',LOCALAPPDATA=str(root/'appdata'))
    import civbot,gamestate,quick_selection,winio,ocr,paired_comparison as paired,batch
    package=Path(paired.read(ROOT/'build/emissary-progress-candidate.json')['folder'])
    private=root/'appdata/CivAutoPlayer';private.mkdir(parents=True)
    shutil.copyfile(package/'comparison-glyphs.json',private/'glyphs.json')
    ocr.DATA_DIR=str(private);ocr.GLYPH_FILE=str(private/'glyphs.json');ocr.UNKNOWN_FILE=str(private/'unknown_glyphs.json')
    ocr._glyphs=json.loads((private/'glyphs.json').read_text());ocr._unknown={}
    prior=Path(old['output'])/'position-02/jobs/start-01-B'
    game=root/'game';shutil.copytree(package/'game',game,ignore=shutil.ignore_patterns('*.SVE','*.MAP'))
    start=Path(old['output'])/'position-02/starts/start-01'
    for suffix in ('SVE','MAP'):shutil.copyfile(start/f'CIVIL0.{suffix}',game/f'CIVIL0.{suffix}')
    context=paired.read(prior/'context.json')
    context.update(game_dir=str(game),appdata=str(root/'appdata'),bot_sha256=paired.digest(ROOT/'civbot.py'),
        glyphs_sha256=paired.digest(private/'glyphs.json'),kind='diagnostic_replay')
    paired.write(root/'context.json',context)
    (root/'TELEMETRY_LOCAL_ONLY').write_text('Local source diagnostic replay. No uploads or training.\n')
    (root/'PROTOCOL.md').write_text('Replay the later viewport-selection B starting save and bot seed with the same Surprise Attack/viewport reuse policy. Source execution with private frozen glyphs and read-only timing/selector instrumentation; not a speed comparison or exact replay of historical timing. Limit three native ticks or five active minutes. Diagnose every unreadable selector with raw six-byte values, layout gate, expected owner, panel, own candidate slots, preceding inputs and the state after full identification. Save at most six failure frames. No memory writes, guessed selectors, retries or weakened rejection rules are added. Nested method wall timings overlap and must not be summed. Root STOP stops the owned bot.\n')
    source=root/'audited-source';source.mkdir()
    for name in ('civbot.py','gamestate.py','quick_selection.py','unit_selection.py','unit_registry.py','tools/trace_selector_fallbacks.py'):
        shutil.copyfile(ROOT/name,source/Path(name).name)
    status=dict(output=str(root),phase='starting',saved_fallbacks=saved['total'],turn_limit=3,active_seconds_limit=300,
        source_execution=True,gameplay_rules_changed=False,source_start=str(start),seed=context['bot_seed'],local_only=True)
    def persist():paired.write(latest,status);paired.write(root/'session.json',status)
    persist();print(json.dumps(status),flush=True)
    stats=defaultdict(lambda:dict(calls=0,seconds=0.0));recent=deque(maxlen=6);failures=[];pending=[]
    active=False;deadline=None;process=None;original_sleep=time.sleep
    stream=(root/'selector-trace.jsonl').open('w',buffering=1)
    def emit(kind,**payload):stream.write(json.dumps(dict(type=kind,time=datetime.now(timezone.utc).isoformat(),**payload))+'\n')
    def timed(original,name):
        def call(*args,**kwargs):
            start_time=time.perf_counter()
            try:return original(*args,**kwargs)
            finally:
                if active:stats[name]['calls']+=1;stats[name]['seconds']+=time.perf_counter()-start_time
        return call
    for name in ('grab','snap','locate_active','try_quick_selection','military_plan','settler_plan','act','step'):
        setattr(civbot.Bot,name,timed(getattr(civbot.Bot,name),name))
    original_press=civbot.Bot.press
    def press(self,k,**kw):
        result=original_press(self,k,**kw)
        recent.append(dict(key=k,native_turn=self.game_clock.current,time=time.monotonic()))
        return result
    civbot.Bot.press=press
    original_verify=quick_selection.Lease.verify
    def verify(lease,snapshot,me,info,image,cities,now):
        result=original_verify(lease,snapshot,me,info,image,cities,now)
        if result[1]=='selected_unit_unreadable':
            diagnosis=snapshot.selection_diagnostics(me);ids={diagnosis.get('displayed'),diagnosis.get('cursor')}
            row=dict(index=len(failures),native_turn=snapshot.native_turn,selector=diagnosis,panel=info.lines[:7],
                lease_unit_id=lease.uid,lease_age=now-lease.created,preceding_inputs=list(recent),
                own_candidates=[u for u in snapshot.units(me) if u['id'] in ids])
            if len(failures)<6:
                frame=root/f"unreadable-{len(failures):02d}.png";image.save(frame);row['frame']=str(frame)
            failures.append(row);pending.append(row['index']);emit('unreadable_selector',**row)
        return result
    quick_selection.Lease.verify=verify
    original_read=civbot.Bot.read_unit_selection
    def read(self):
        start_time=time.perf_counter();pending.clear()
        try:
            result=original_read(self)
            if pending:
                info,frames,pos,cities,s,me,error=result
                emit('after_full_identification',failures=list(pending),seconds=time.perf_counter()-start_time,
                    selector=s.selection_diagnostics(me) if s is not None and me is not None else None,
                    error=error,panel=info.lines[:7],position=pos)
            return result
        finally:
            if active:stats['read_unit_selection']['calls']+=1;stats['read_unit_selection']['seconds']+=time.perf_counter()-start_time
    civbot.Bot.read_unit_selection=read
    original_run=civbot.Bot.run;original_stop=civbot.Bot.should_stop
    def run(self):
        nonlocal active,deadline
        active=True;deadline=time.monotonic()+300
        try:return original_run(self)
        finally:active=False
    civbot.Bot.run=run
    civbot.Bot.should_stop=lambda self:bool(deadline and time.monotonic()>=deadline) or original_stop(self)
    time.sleep=timed(original_sleep,'sleep')
    config=root/'dosbox.conf';config.write_text((package/'dosbox-base.conf').read_text().split('[autoexec]')[0]+'\n[autoexec]\nmount c "'+str(game)+'"\nc:\nciv\n')
    try:
        batch.set_awake(True)
        startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=4
        with (root/'dosbox.log').open('w') as log:
            process=subprocess.Popen([str(package/'dosbox/DOSBox.exe'),'-conf',str(config)],startupinfo=startup,stdout=log,stderr=log)
        end=time.monotonic()+30
        while winio.find_dosbox(process.pid) is None and time.monotonic()<end:original_sleep(.2)
        status.update(phase='running',dosbox_pid=process.pid);persist()
        sys.argv=[str(ROOT/'civbot.py'),'--dosbox-pid',str(process.pid),'--comparison-context',str(root/'context.json'),
            '--turns','3','--no-wait','--runs-dir',str(root/'episodes'),'--difficulty','prince',
            '--stop-file',str(root/'STOP'),'--status-file',str(root/'status.json'),'--label','read-only-selector-trace']
        civbot.main()
        episode=next((root/'episodes').glob('*/summary.json'));summary=paired.read(episode)
        status.update(phase='finished',reason=summary['reason'],completed_turns=summary.get('completed_turns'),
            unreadable_count=len(failures),reasons=dict(Counter(r['selector']['reason'] for r in failures)),timings=dict(stats),
            summary=str(episode),finished=datetime.now(timezone.utc).isoformat())
    except BaseException as exc:
        status.update(phase='needs_attention',error=repr(exc));raise
    finally:
        time.sleep=original_sleep
        if process and process.poll() is None:process.terminate();process.wait(timeout=10)
        batch.set_awake(False);stream.close();persist();print(json.dumps(status),flush=True)


if __name__=='__main__':main()
