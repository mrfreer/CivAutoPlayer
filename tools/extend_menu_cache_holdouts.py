"""One explicit deadline-budget amendment; never retry an unfavorable result."""
import argparse,json,os,shutil,subprocess,sys,time
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.validate_menu_cache import read,write,hashes,digest,summarize_job,pair_result


def deadline_censored(row):
    return (row.get('reason')=='user_stop' and row.get('main_seconds',0)>=600
            and row.get('turns',20)<20 and row.get('control_errors',0)==0
            and row.get('maximum_event_gap_seconds',999)<=120)


def main(base):
    from launch_attacking_12hour import free_commit
    import batch
    prior=read(base/'session.json');oldplan=read(base/'plan.json')
    if prior['phase']!='needs_attention' or (base/'STOP').exists() or not (base/'DEADLINE_CONTINGENCY.json').exists():
        raise RuntimeError('No eligible deadline-only amendment')
    censored=[p for p in prior.get('holdout_pairs',[]) if not p['result']['valid']
              and any(deadline_censored(p['result'][arm]) for arm in ('control','candidate'))]
    if not censored:raise RuntimeError('Do not retry completed unfavorable timings or unrelated technical failures')
    if not prior.get('assessment',{}).get('passed_practical_gate'):raise RuntimeError('Replication gate did not pass')
    if hashes()!=oldplan['source_sha256']:raise RuntimeError('Parser/controller sources changed')
    root=base/('deadline-extension-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'));root.mkdir();(root/'runs').mkdir()
    (root/'TELEMETRY_LOCAL_ONLY').write_text('Local validation amendment. No uploads or training.\n')
    plan=dict(oldplan,per_job_seconds=1200,parent_validation=str(base),
              amendment=read(base/'DEADLINE_CONTINGENCY.json'),extension_controller_sha256=digest(__file__))
    write(root/'plan.json',plan);shutil.copy2(__file__,root/'extension-controller.py')
    s=dict(prior,output=str(root),phase='timed_trials',pid=os.getpid(),parent_validation=str(base),
           excluded_censored_holdouts=prior.get('holdout_pairs',[]),holdout_pairs=[],
           amended_at=datetime.now(timezone.utc).isoformat())
    for key in ('error','active_child_pid','active_job','validated','finished'):s.pop(key,None)
    latest=ROOT/'build/menu-cache-validation-latest.json'
    def persist():write(root/'session.json',s);write(latest,s)
    def frozen():
        if hashes()!=plan['source_sha256'] or digest(__file__)!=plan['extension_controller_sha256']:
            raise RuntimeError('Validation source version changed')
    def job(name,index,arm):
        frozen()
        if free_commit()<2*1024**3:raise RuntimeError('Insufficient memory reserve')
        folder=root/'runs'/name;s['active_job']=name;persist()
        cmd=[sys.executable,str(ROOT/'tools/run_timing_baseline.py'),'--position','early','--turns','20',
             '--max-seconds','1200','--no-profiler','--panel-cache',arm,'--seed',str(19001+index*10),
             '--save',plan['holdouts'][index]['save'],'--output',str(folder)]
        with (root/(name+'.log')).open('w') as log:
            proc=subprocess.Popen(cmd,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
            s['active_child_pid']=proc.pid;persist();started=time.monotonic()
            while proc.poll() is None:
                if (root/'STOP').exists() or free_commit()<512*1024**2 or time.monotonic()-started>1320:
                    (folder/'STOP').touch()
                    try:proc.wait(timeout=60)
                    except subprocess.TimeoutExpired:proc.terminate();proc.wait(timeout=10)
                    raise RuntimeError('Amended validation stopped or exhausted reserve')
                time.sleep(1)
        frozen()
        if proc.returncode:raise RuntimeError('Amended trial failed; retain raw records')
        row=summarize_job(folder);s['jobs'].append(dict(name=name,**row));s.pop('active_child_pid',None);persist()
        return row
    persist()
    try:
        batch.set_awake(True)
        for index in range(2):
            order=['rowscache','control'] if index==0 else ['control','rowscache'];rows={}
            for arm in order:rows[arm]=job(f'holdout-{index+1}-{arm}',index,arm)
            result=pair_result(rows['control'],rows['rowscache'])
            s['holdout_pairs'].append(dict(name=f'holdout-{index+1}',position='archived_holdout',
                                          order=order,seed=19001+index*10,result=result));persist()
            if not result['valid']:raise RuntimeError('Amended pair invalid; no further automatic retry')
        s.update(phase='finished',finished=datetime.now(timezone.utc).isoformat(),
                 validated=all(p['result']['valid'] and p['result']['reduction']>0 for p in s['holdout_pairs']))
        persist()
    except BaseException as exc:s.update(phase='needs_attention',error=repr(exc));persist();raise
    finally:batch.set_awake(False)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--base',type=Path,required=True);args=ap.parse_args();main(args.base)
