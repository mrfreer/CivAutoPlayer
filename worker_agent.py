"""Portable Windows worker: bounded games, per-computer enrollment and uploads."""
import argparse
from datetime import datetime
import getpass
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
import uuid

SERVER='https://167.99.233.125'
MIXED_PROFILES=('army-aggressive','builder','balanced','science')
PROFILES=(*MIXED_PROFILES,'surprise-attack')


def home():
    return Path(sys.executable).parent if getattr(sys,'frozen',False) else Path(__file__).parent


def command(mode):
    return ([sys.executable] if getattr(sys,'frozen',False) else [sys.executable,str(Path(__file__).resolve())])+[mode]


def plan(profiles,workers):
    if profiles not in (*PROFILES,'mixed') or not 1<=workers<=12:raise ValueError('Invalid worker settings')
    if profiles=='mixed' and workers%len(MIXED_PROFILES):raise ValueError('Mixed mode requires 4, 8 or 12 workers')
    return [MIXED_PROFILES[i%len(MIXED_PROFILES)] if profiles=='mixed' else profiles for i in range(workers)]


def check(root):
    required=['Civ Auto Player.exe','dosbox/DOSBox.exe','dosbox/SDL.dll','dosbox/SDL_net.dll',
              'game/CIV.EXE','game/ERROR.TXT','dosbox-base.conf']
    missing=[name for name in required if not (root/name).is_file()]
    if missing:raise ValueError('Missing package files: '+', '.join(missing))
    manifest=json.loads((root/'package-manifest.json').read_text(encoding='utf-8'))
    import hashlib
    for name,digest in manifest['sha256'].items():
        path=(root/name).resolve()
        if not path.is_relative_to(root.resolve()):raise ValueError('Invalid manifest path')
        if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:raise ValueError('Package file changed: '+name)
    return manifest


def spawn(args,root,log):
    out=log.open('w',encoding='utf-8')
    try:return subprocess.Popen(args,cwd=root,stdout=out,stderr=subprocess.STDOUT,
                                creationflags=subprocess.CREATE_NO_WINDOW)
    finally:out.close()


def stop_all(root):
    for trials in (root/'data/batches').glob('*/worker-*/trials'):
        (trials/'STOP').touch()
    for experiment in (root/'data/comparisons').glob('*'):
        if experiment.is_dir():(experiment/'STOP').touch()


def run(root,profile,workers,hours,comparison=False,compare_a='balanced',compare_b='balanced'):
    import msvcrt
    from telemetry_uploader import post,read
    profiles=['balanced'] if comparison else plan(profile,workers)
    check(root)
    data=root/'data';data.mkdir(exist_ok=True)
    lock=(data/'controller.lock').open('a+b');lock.seek(0);lock.write(b'0');lock.flush();lock.seek(0)
    try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
    except OSError:raise ValueError('A worker session is already running in this folder')
    processes=[];uploader=None;upload_stop=None;awake=False
    try:
        credential=data/'worker-credential.json'
        if not credential.exists():
            print('Create a computer setup code on the dashboard, then paste it here.')
            code=getpass.getpass('One-time setup code (hidden): ').strip()
            value=post(SERVER+'/api/v1/enroll',code,{})
            if value.get('role')!='worker':raise ValueError('Enrollment failed')
            import os
            fd=os.open(credential,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,'w',encoding='utf-8') as stream:json.dump(value,stream)
        identity=read(credential)
        # Validate access before starting games; this does not disclose the token.
        post(SERVER+'/api/v1/heartbeat',identity['token'],dict(workers=[],phase='starting'))
        run_id=datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6]
        upload_root=data/('comparisons' if comparison else 'batches')
        session=upload_root/run_id
        if comparison:
            import paired_comparison
            from batch import set_awake
            saves=sorted((root/'comparison-starts').glob('*/CIVIL0.SVE'))
            if len(saves)!=3:raise ValueError('The comparison needs all three packaged starting positions')
            paired_comparison.prepare(session,saves,10,compare_a,compare_b)
            set_awake(True);awake=True
        else:session.mkdir(parents=True)
        deadline=time.time()+hours*3600
        print(f"Computer: {identity['worker_id']}. "+(f'Controlled comparison: {compare_a} versus {compare_b}, three saved positions, ten turns each.' if comparison else f'{workers} worker(s), {hours:g} hours, {profile}.'))
        print('Close with Ctrl+C or double-click Stop Workers.cmd. Keep Windows signed in.')
        print('Results:',session)
        if comparison:
            processes.append(spawn(command('--internal-paired')+['run','--output',str(session),
                '--bot',str(root/'Civ Auto Player.exe'),'--dosbox',str(root/'dosbox/DOSBox.exe'),
                '--base-config',str(root/'dosbox-base.conf'),'--game-dir',str(root/'game'),
                '--glyph-template',str(root/'comparison-glyphs.json'),'--background-window','--max-seconds','900'],
                root,session/'supervisor.log'))
        for index,strategy in enumerate([] if comparison else profiles,1):
            remaining=(deadline-time.time())/3600
            if remaining<=0:break
            folder=session/f'worker-{index}';folder.mkdir()
            shutil.copytree(root/'game',folder/'game-source')
            args=command('--internal-batch')+[
                '--output',str(folder/'trials'),'--base-config',str(root/'dosbox-base.conf'),
                '--game-dir',str(folder/'game-source'),'--bot',str(root/'Civ Auto Player.exe'),
                '--dosbox',str(root/'dosbox/DOSBox.exe'),'--bot-profile',strategy,
                '--background-window','--games','1000','--max-attempts','1000','--turns','0',
                '--max-seconds','43200','--max-hours',str(remaining),'--stall-seconds','600',
                '--continue-on-failure','--failure-cooldown','60','--keep-awake','--split','eval',
                '--seed',str(3000+index*100)]
            processes.append(spawn(args,root,folder/'supervisor.log'))
            print(f'Worker {index}: {strategy}',flush=True)
            if index<len(profiles):time.sleep(7)
        upload_stop=data/('upload-stop-'+run_id)
        upload_state=data/('comparison-upload-state.json' if comparison else 'upload-state.json')
        uploader=spawn(command('--internal-upload')+[
            '--url',SERVER,'--credential',str(credential),'--root',str(upload_root),
            '--state',str(upload_state),'--watch','--stop-file',str(upload_stop)],
            root,data/'upload.log')
        while any(p.poll() is None for p in processes):
            if uploader.poll() is not None:raise RuntimeError('Uploader stopped; inspect data/upload.log')
            time.sleep(2)
    finally:
        stop_all(root)
        for process in processes:
            try:process.wait(timeout=45)
            except subprocess.TimeoutExpired:
                subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'],capture_output=True)
        if uploader:
            upload_stop.touch()
            try:uploader.wait(timeout=90)
            except subprocess.TimeoutExpired:uploader.terminate();uploader.wait()
            # A final pass uploads summaries written while the watcher was stopping.
            final=spawn(command('--internal-upload')+[
                '--url',SERVER,'--credential',str(data/'worker-credential.json'),
                '--root',str(upload_root),'--state',str(upload_state)],root,data/'final-upload.log')
            try:final.wait(timeout=90)
            except subprocess.TimeoutExpired:final.terminate();final.wait()
        if awake:
            from batch import set_awake
            set_awake(False)
        lock.close()
    print('Session finished. Local results retained. See data/upload.log for upload status.')


def main():
    if len(sys.argv)>1 and sys.argv[1]=='--internal-paired':
        sys.argv.pop(1)
        import paired_comparison
        return paired_comparison.main()
    if len(sys.argv)>1 and sys.argv[1] in ('--internal-batch','--internal-upload'):
        mode=sys.argv.pop(1)
        if mode=='--internal-batch':
            import batch
            return batch.main()
        import telemetry_uploader
        return telemetry_uploader.main()
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--profile',choices=(*PROFILES,'mixed'),default='balanced')
    ap.add_argument('--workers',type=int,default=1);ap.add_argument('--hours',type=float,default=12)
    ap.add_argument('--check',action='store_true');ap.add_argument('--stop',action='store_true')
    ap.add_argument('--comparison',action='store_true',help='six saved-start A/A runs; one sequential worker')
    ap.add_argument('--compare-profile-a',choices=PROFILES,default='balanced')
    ap.add_argument('--compare-profile-b',choices=PROFILES,default='balanced')
    ap.add_argument('--choose-comparison',action='store_true',help='prompt for baseline and candidate personalities')
    args=ap.parse_args();root=home()
    if args.check:
        manifest=check(root);print('Package verified:',manifest['version']);return
    if args.stop:stop_all(root);print('Stop requested. Results will be retained.');return
    if len(sys.argv)==1:
        print('Civ Auto Player — Windows worker')
        print('1 Army Aggressive  2 Builder  3 Balanced  4 Mixed (equal slots)  5 Controlled comparison  6 Science  7 Surprise Attack')
        selection=input('Personality [3]: ').strip() or '3'
        if selection not in ('1','2','3','4','5','6','7'):raise ValueError('Choose 1 through 7')
        args.comparison=selection=='5'
        if args.comparison:
            args.compare_profile_a=input('Baseline profile [balanced]: ').strip() or 'balanced'
            args.compare_profile_b=input('Candidate profile [balanced; science is available]: ').strip() or 'balanced'
        if not args.comparison:
            args.profile={'1':'army-aggressive','2':'builder','3':'balanced','4':'mixed','6':'science','7':'surprise-attack'}[selection]
            args.workers=int(input('Workers [1, or 4 for Mixed]: ').strip() or ('4' if args.profile=='mixed' else '1'))
            args.hours=float(input('Hours [12]: ').strip() or '12')
    if not 0<hours_valid(args.hours)<=12:raise ValueError('Choose a run lasting up to 12 hours')
    if args.choose_comparison:
        args.comparison=True
        print('Profiles: army-aggressive, builder, balanced, science, surprise-attack')
        args.compare_profile_a=input('Baseline profile [balanced]: ').strip() or 'balanced'
        args.compare_profile_b=input('Candidate profile [balanced; science is available]: ').strip() or 'balanced'
    run(root,args.profile,args.workers,args.hours,args.comparison,args.compare_profile_a,args.compare_profile_b)


def hours_valid(value):
    import math
    return value if math.isfinite(value) else 0


if __name__=='__main__':
    raise SystemExit('This multi-profile worker is archived. Use Start Autoplay.ps1 for the current local baseline.')
