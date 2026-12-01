"""Native field and calendar-boundary checks in disposable local games."""
from pathlib import Path
from datetime import datetime,timezone
import json,os,sys,shutil,struct,subprocess,time,hashlib
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
folder=ROOT/'build'/('native-turn-clock-probe-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'));folder.mkdir()
os.environ.update(CIVBOT_BACKGROUND_WINDOW='1',SDL_VIDEODRIVER='windib',LOCALAPPDATA=str(folder/'appdata'))
import civbot,winio,turn_accounting,experiments
package=Path(json.loads((ROOT/'build/all-profiles-offense-candidate.json').read_text())['folder'])
glyph=folder/'appdata/CivAutoPlayer/glyphs.json';glyph.parent.mkdir(parents=True);shutil.copyfile(package/'comparison-glyphs.json',glyph)
rows=[]
for name,slot,engineered in (('era-crossing-read',7,False),('year-step-boundary',4,True)):
    target=folder/name;target.mkdir();game=target/'game';shutil.copytree(package/'game',game)
    source=Path('C:/Users/David/Downloads/CIVILIZATION')/f'CIVIL{slot}.SVE'
    original=source.read_bytes();data=bytearray(original)
    if engineered:
        struct.pack_into('<H',data,0,248);struct.pack_into('<h',data,8,960)
    (game/'CIVIL0.SVE').write_bytes(data);shutil.copyfile(source.with_suffix('.MAP'),game/'CIVIL0.MAP')
    config=target/'dosbox.conf';config.write_text((package/'dosbox-base.conf').read_text().split('[autoexec]')[0]+'\n[autoexec]\nmount c "'+str(game)+'"\nc:\nciv\n')
    process=None;recorder=None;bot=None
    try:
        startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=4
        with (target/'dosbox.log').open('w') as log:
            process=subprocess.Popen([str(package/'dosbox/DOSBox.exe'),'-conf',str(config)],startupinfo=startup,stdout=log,stderr=log)
        hwnd=None;end=time.monotonic()+30
        while hwnd is None and time.monotonic()<end:hwnd=winio.find_dosbox(process.pid);time.sleep(.2)
        assert hwnd;winio.TARGET_HWND=hwnd;civbot.LOG_DIR=str(target)
        assert civbot.start_saved_game(hwnd)
        bot=civbot.Bot(hwnd,max_turns=3 if engineered else None);bot.me=1;bot.bot_profile='science'
        snap=bot.snap(max_age=0)
        expected=struct.unpack_from('<H',data,0)[0];year=struct.unpack_from('<h',data,8)[0]
        assert snap.native_turn==expected and snap.year==year
        row=dict(name=name,engineered_fixture=engineered,training_allowed=False,
            source=str(source),source_sha256=hashlib.sha256(original).hexdigest(),
            start_native_turn=snap.native_turn,start_year=snap.year)
        if engineered:
            changed=[i for i,(a,b) in enumerate(zip(original,data)) if a!=b]
            assert all(i in (0,1,8,9) for i in changed)
            row['changed_save_offsets']=changed
            recorder=experiments.EpisodeRecorder(target/'episodes',dict(turn_limit=3,turn_accounting=turn_accounting.VERSION,split='eval',diagnostic_only=True))
            bot.recorder=recorder;bot.revolution_done=True;bot.revolution_turn=0
            try:reason=bot.run()
            except civbot.BotStop as exc:reason=exc.reason
            recorder.finish(reason)
            final=bot.snap(max_age=0);row.update(reason=reason,clock=bot.game_clock.evidence(),
                final_native_turn=final.native_turn,final_year=final.year)
            assert reason=='turn_limit' and final.native_turn==251 and final.year==1010
            events=[json.loads(line) for line in (recorder.directory/'events.jsonl').read_text().splitlines()]
            row['observed_calendar']=[(e['native_turn'],e['native_year']) for e in events if e['type']=='game_clock']
            assert (250,1000) in row['observed_calendar'] and (251,1010) in row['observed_calendar']
        bot.grab().img.save(target/'final.png');rows.append(row)
        print(json.dumps(row),flush=True)
    except BaseException:
        if bot:
            try:
                bot.grab().img.save(target/'failure.png')
                snap=bot.snap(max_age=0)
                if snap:(target/'failure-snapshot.bin').write_bytes(snap.raw)
            except Exception:pass
        raise
    finally:
        if process and process.poll() is None:process.terminate();process.wait(timeout=10)
report=dict(output=str(folder),passed=len(rows)==2,cases=rows,diagnostic_only=True,training_allowed=False)
(ROOT/'build/native-turn-clock-probe-latest.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
