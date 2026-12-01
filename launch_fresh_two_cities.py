"""Four-attempt, three-hour fresh-game conquest test; never edits game strategy."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
import argparse,hashlib,json,os,shutil,subprocess,sys,time
from capture_objective import Tracker
from launch_attacking_12hour import free_commit,save
import batch

ROOT=Path(__file__).resolve().parent
LATEST=ROOT/'build/fresh-two-city-session.json'

def scan(root,trackers,offsets):
    for path in root.glob('worker-*/trials/attempt-*/episodes/*/events.jsonl'):
        identity=str(path);tracker=trackers.setdefault(identity,Tracker())
        with path.open('rb') as stream:
            stream.seek(offsets.get(identity,0))
            while True:
                position=stream.tell();line=stream.readline()
                if not line or not line.endswith(b'\n'):
                    offsets[identity]=position;break
                offsets[identity]=stream.tell()
                try:tracker.event(json.loads(line))
                except (ValueError,KeyError,TypeError):continue
    return [dict(episode=str(Path(path).parent),**tracker.status()) for path,tracker in trackers.items()]

def control(root):
    session=json.loads((root/'session.json').read_text());session['pid']=os.getpid()
    deadline=datetime.fromisoformat(session['expected_stop']).timestamp();children=[];trackers={};offsets={}
    def persist():
        save(root/'session.json',session);save(LATEST,session)
    try:
        batch.set_awake(True)
        for index,worker in enumerate(map(Path,session['worker_directories'])):
            if (root/'STOP').exists():session['stop_reason']='user_stop';break
            if time.time()>=deadline:session['stop_reason']='time_limit';break
            if free_commit()<1024**3:session['stop_reason']='memory_reserve';break
            command=[sys.executable,str(ROOT/'batch.py'),'--output',str(worker/'trials'),
                '--games',str(session['attempts_per_worker']),'--max-attempts',str(session['attempts_per_worker']),'--turns','500','--max-hours',str(max(.001,(deadline-time.time())/3600)),
                '--max-seconds','10800','--stall-seconds','600','--continue-on-failure','--failure-cooldown','30',
                '--keep-awake','--split','eval','--seed',str(120001+index*10000),'--difficulty','prince',
                '--bot-profile','surprise-attack','--background-window','--bot',session['bot'],
                '--dosbox',session['dosbox'],'--base-config',session['base_config'],'--game-dir',str(worker/'game')]
            environment=dict(os.environ,LOCALAPPDATA=str(worker/'appdata'),OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
            log=(worker/'supervisor.log').open('w')
            process=subprocess.Popen(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,env=environment,creationflags=subprocess.CREATE_NO_WINDOW)
            children.append((process,log));session['worker_pids'].append(process.pid);persist();time.sleep(5)
        session['phase']='running';persist()
        while True:
            session['game_progress']=scan(root,trackers,offsets)
            goal=next((r for r in session['game_progress'] if r['two_city_retention_goal']),None)
            reason=session.get('stop_reason')
            if goal:
                reason='two_enemy_cities_held_ten_turns_in_one_game';session.setdefault('goal_proof',goal)
                if not (root/'GOAL_REACHED.json').exists():save(root/'GOAL_REACHED.json',goal)
            elif (root/'STOP').exists():reason='user_stop'
            elif time.time()>=deadline:reason='time_limit'
            elif free_commit()<512*1024**2:reason='memory_reserve'
            elif shutil.disk_usage(ROOT).free<2*1024**3:reason='disk_reserve'
            if reason:
                session['stop_reason']=reason
                for worker in map(Path,session['worker_directories']):(worker/'trials/STOP').touch()
            persist()
            if not any(p.poll() is None for p,_ in children):break
            time.sleep(5)
    finally:
        for worker in map(Path,session['worker_directories']):(worker/'trials/STOP').touch()
        for process,log in children:
            if process.poll() is None:
                try:process.wait(timeout=45)
                except subprocess.TimeoutExpired:batch.stop_process(process)
            log.close()
        batch.set_awake(False)
        session['phase']='finished';session['finished']=datetime.now(timezone.utc).isoformat()
        session['game_progress']=scan(root,trackers,offsets)
        session['worker_exit_codes']=[p.poll() for p,_ in children]
        session.setdefault('stop_reason','attempts_complete');persist()

def launch(workers_count=2):
    if LATEST.exists():
        previous=json.loads(LATEST.read_text())
        if previous.get('phase')!='finished':raise SystemExit('A conquest test is already recorded active; inspect it first')
    candidate=ROOT/'build/roster-followthrough-candidate.json'
    if not candidate.exists():candidate=ROOT/'build/irrigation-recovery-candidate.json'
    if not candidate.exists():candidate=ROOT/'build/unit-readiness-candidate.json'
    if not candidate.exists():candidate=ROOT/'build/emissary-progress-candidate.json'
    release=json.loads(candidate.read_text());package=Path(release['folder'])
    manifest=json.loads((package/'package-manifest.json').read_text())
    for name,expected in manifest['sha256'].items():
        assert hashlib.sha256((package/name).read_bytes()).hexdigest()==expected,name
    if free_commit()<(1+workers_count)*1024**3 or shutil.disk_usage(ROOT).free<4*1024**3:raise SystemExit('Insufficient memory/disk reserve; nothing launched')
    now=datetime.now(timezone.utc);deadline=now+timedelta(hours=3)
    root=ROOT/'batches'/('fresh-two-city-'+now.strftime('%Y%m%dT%H%M%SZ'));root.mkdir()
    workers=[]
    for index in range(1,workers_count+1):
        worker=root/f'worker-{index:02d}';worker.mkdir();shutil.copytree(package/'game',worker/'game')
        assert not list((worker/'game').glob('*.SVE')) and not list((worker/'game').glob('*.MAP'))
        glyph=worker/'appdata/CivAutoPlayer/glyphs.json';glyph.parent.mkdir(parents=True);shutil.copyfile(package/'comparison-glyphs.json',glyph)
        (worker/'trials').mkdir();workers.append(str(worker))
    (root/'TELEMETRY_LOCAL_ONLY').write_text('Fresh-game evaluation. No uploads or training.\n')
    protocol=f'{workers_count} concurrent Surprise Attack worker(s), Prince, ordinary new games with private game/OCR folders. Maximum {4//workers_count} attempts per worker (four total), 500 native turns per attempt, three-hour overall deadline, automatic resource reserves. First bot seed 120002 matches the Berlin bot tie-breaking seed, not its uncontrolled world seed. No saved starts, edited RAM, weakened rivals or extra resources. Use the verified emissary-fix Windows release; learned destination ranking and donor-safety experiments are off. Count distinct first ownership transfers from another civilization into our empire within a single episode; exclude founding, tribal cities, barbarian owner zero and our own recaptures. Record combat corroboration. Stop the whole batch after one game holds at least two combat-corroborated conquests for ten consecutive observed native ticks, or at the resource/time/attempt limits. Two captures without retention are a separate milestone, not failure erased from the report. No Civilization victory claim. No new strategy changes or ML training.\n'
    (root/'PROTOCOL.md').write_text(protocol)
    session=dict(output=str(root),phase='starting',started=now.isoformat(),expected_stop=deadline.isoformat(),expected_stop_local=deadline.astimezone().isoformat(),
        hours=3,workers=workers_count,attempts_per_worker=4//workers_count,max_attempts_total=4,turn_limit=500,profile='surprise-attack',difficulty='prince',local_only=True,
        worker_directories=workers,worker_pids=[],game_progress=[],package_version=release['version'],
        bot=str(package/'Civ Auto Player.exe'),bot_sha256=release['bot_sha256'],dosbox=str(package/'dosbox/DOSBox.exe'),base_config=str(package/'dosbox-base.conf'),
        learned_destination_ranking=False,donor_safety=False,start_kind='new_game_requested',world_seed='uncontrolled',
        objective='two distinct enemy cities captured in one game; measure ten-turn retention separately')
    save(root/'session.json',session)
    evidence=root/'controller-source';evidence.mkdir()
    for name in ('launch_fresh_two_cities.py','capture_objective.py','batch.py'):shutil.copyfile(ROOT/name,evidence/name)
    with (root/'controller.log').open('w') as log:
        process=subprocess.Popen([sys.executable,str(Path(__file__).resolve()),'--control',str(root)],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
    session['pid']=process.pid;save(LATEST,session);print(json.dumps(session,indent=2))

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--control',type=Path);ap.add_argument('--workers',type=int,choices=(1,2),default=2);args=ap.parse_args()
    control(args.control) if args.control else launch(args.workers)
