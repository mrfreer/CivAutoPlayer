"""Continue a stopped frozen experiment with six profiles and explicit attempt provenance."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import paired_comparison as paired
from launch_attacking_12hour import free_commit
from tools.run_profile_tournament import PROFILES, report, schedule


def prepare(source, hours=60):
    source=source.resolve()
    if paired.read(source/'session.json')['phase']!='finished':
        raise RuntimeError('Source tournament must be stopped')
    old=paired.read(source/'plan.json')
    for relative,digest in old['frozen_sha256'].items():
        if paired.digest(source/relative)!=digest:
            raise RuntimeError('Original frozen input changed: '+relative)
    if not 0<hours<=60:raise ValueError('Choose up to 60 hours')
    if shutil.disk_usage(ROOT).free<4*1024**3:
        raise RuntimeError('Insufficient disk reserve')
    latest=ROOT/'build/profile-tournament-latest.json'
    if latest.exists():
        current=Path(paired.read(latest)['output'])
        if paired.read(current/'session.json')['phase'] not in ('finished','needs_attention'):
            raise RuntimeError('Another tournament is active')
    folder=ROOT/'comparisons'/('profile-continuation-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    folder.mkdir()
    for name in ('assets','starts','controller'):
        shutil.copytree(source/name,folder/name,ignore=shutil.ignore_patterns('__pycache__'))
    # Gameplay code and executable stay byte-identical; only scheduling/reporting change.
    shutil.copyfile(ROOT/'tools/run_profile_tournament.py',folder/'controller/tools/run_profile_tournament.py')
    old_rows={r['id']:r for r in paired.read(source/'report.json')['jobs']}
    jobs=schedule(maps=len(old['starts']))[:2]
    for original in old['jobs']:
        if original['phase']!='main' or original['profile'] not in PROFILES:continue
        job=dict(original);previous=old_rows.get(job['id'],{})
        attempt=source/'jobs'/job['id']
        if previous.get('score',{}).get('valid') and previous.get('fingerprint'):
            job['reused_from']=str(attempt)
            shutil.copytree(attempt,folder/'jobs'/job['id'])
        elif attempt.exists():
            job['retry_of']=str(attempt)
            job['previous_ending']=previous.get('result',{}).get('reason','incomplete_attempt')
        jobs.append(job)
    deadline=time.time()+hours*3600
    plan=dict(old,id=folder.name,profiles=PROFILES,jobs=jobs,hours=hours,deadline=deadline,
              expected_stop=datetime.fromtimestamp(deadline,timezone.utc).isoformat(),
              expected_stop_local=datetime.fromtimestamp(deadline).astimezone().isoformat(),
              continuation_of=str(source),
              protocol='Six-profile continuation on the original 30 frozen maps and original binary, assets, seeds, environment and 150-turn horizon. '
              'Valid previous games retained with provenance; invalid/interrupted attempts retried once in separate directories. '
              'No BERZERKER jobs. Two fresh ten-turn pilots gate new games. Two workers, 60-hour cap, original per-game watchdogs. '
              'All previous failures remain in the source report; rank only common valid maps. No automatic retries or policy changes.')
    plan['frozen_sha256']={str(p.relative_to(folder)):paired.digest(p)
        for name in ('assets','starts','controller') for p in (folder/name).rglob('*') if p.is_file()}
    paired.write(folder/'plan.json',plan)
    (folder/'TELEMETRY_LOCAL_ONLY').write_text('Local evaluation only.\n')
    state=dict(phase='prepared',active=[])
    rows=report(folder,plan,state)
    for row in rows:
        if row.get('reused_from') and not row.get('score',{}).get('valid'):
            raise RuntimeError('Reused result failed fresh validation: '+row['id'])
    paired.write(folder/'session.json',dict(state,output=str(folder)))
    return folder


def launch(folder, wait_for_memory=False):
    plan=paired.read(folder/'plan.json')
    if paired.read(folder/'session.json')['phase']!='prepared':raise RuntimeError('Already launched')
    if wait_for_memory:
        import batch
        batch.set_awake(True)
        try:
            until=time.monotonic()+7200
            while free_commit()<3*1024**3:
                paired.write(folder/'launch-status.json',dict(phase='waiting_for_memory',
                    free_commit_gib=round(free_commit()/2**30,2),updated=datetime.now(timezone.utc).isoformat()))
                if (folder/'STOP').exists():raise RuntimeError('Launch cancelled')
                if time.monotonic()>=until:raise RuntimeError('Memory wait timed out after two hours; no games launched')
                time.sleep(10)
        finally:batch.set_awake(False)
    if (folder/'STOP').exists():raise RuntimeError('Launch cancelled')
    if free_commit()<3*1024**3:raise RuntimeError('Insufficient launch memory')
    if shutil.disk_usage(folder).free<4*1024**3:raise RuntimeError('Insufficient launch disk')
    deadline=time.time()+plan['hours']*3600
    plan.update(deadline=deadline,expected_stop=datetime.fromtimestamp(deadline,timezone.utc).isoformat(),
                expected_stop_local=datetime.fromtimestamp(deadline).astimezone().isoformat())
    paired.write(folder/'plan.json',plan)
    paired.write(folder/'session.json',dict(phase='starting',output=str(folder)))
    with (folder/'controller.log').open('w') as log:
        proc=subprocess.Popen([sys.executable,str(folder/'controller/tools/run_profile_tournament.py'),
            '--control','--folder',str(folder)],cwd=folder/'controller',stdout=log,stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW)
    receipt=dict(output=str(folder),pid=proc.pid,expected_stop=plan['expected_stop'],expected_stop_local=plan['expected_stop_local'])
    paired.write(ROOT/'build/profile-tournament-latest.json',receipt)
    paired.write(folder/'launch-status.json',dict(phase='launched',**receipt))
    print(receipt,flush=True)


if __name__=='__main__':
    raise SystemExit('Personality tournaments are retired. Use Start Autoplay.ps1 for the single baseline bot.')
