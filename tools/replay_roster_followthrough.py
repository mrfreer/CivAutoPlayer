"""Bounded functional replay of city roster freshness and campaign follow-through."""
from pathlib import Path
from datetime import datetime,timezone
import json,subprocess,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import batch
import paired_comparison as paired
from launch_attacking_12hour import free_commit
from tools.run_quick_selection_comparison import audit


def main():
    latest=ROOT/'build/roster-followthrough-replay-latest.json'
    if latest.exists() and paired.read(latest).get('phase')!='finished':raise RuntimeError('Existing readiness replay needs review')
    assert paired.read(ROOT/'build/selector-trace-latest.json')['phase']=='finished'
    if free_commit()<2*1024**3:raise RuntimeError('Insufficient memory reserve')
    binary=ROOT/'dist-roster-followthrough/Civ Auto Player.exe'
    checks=audit(binary,'roster-targeted-tests.log',('unit_readiness','gamestate','unit_roster','campaign','project_safety'))
    package=Path(paired.read(ROOT/'build/irrigation-recovery-candidate.json')['folder'])
    old=Path(paired.read(ROOT/'build/viewport-selection-comparison-latest.json')['output'])
    root=ROOT/'comparisons'/('roster-followthrough-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    plan=paired.prepare(root,[old/'position-02/starts/start-01/CIVIL0.SVE'],turns=6,
        profile_a='surprise-attack',profile_b='surprise-attack',variant_b='unit_readiness')
    plan['jobs']=[j for j in plan['jobs'] if j['replica']=='B'];plan['kind']='diagnostic_replay'
    for job in plan['jobs']:job['seed']+=1000
    paired.write(root/'plan.json',plan)
    (root/'TELEMETRY_LOCAL_ONLY').write_text('Local functional readiness replay. No uploads or training.\n')
    (root/'PROTOCOL.md').write_text('Functional replay of the later save from the selector trace, paired seed 10001, Surprise Attack profile, six exact native ticks. Normal input timing and full identification; experimental identity/viewport reuse off. Readiness enabled, with no-input refresh passes up to 1.2 seconds and a 30-second unchanged-transition deadline. Verify actual readiness waits, scene/native-turn yields, no keypresses inside waits, exact horizon and no control/Enter/readiness failures. Single arm, not a speed or strategy comparison. User STOP retained; 10-minute wall cap and five-minute progress watchdog. No memory writes, uploads, training or server deployment.\n')
    source=root/'audited-source';source.mkdir()
    for name in ('civbot.py','unit_readiness.py','gamestate.py','quick_selection.py','expansion_trial.py','unit_selection.py','tools/replay_roster_followthrough.py','unit_roster.py','campaign.py','production.py','project_safety.py'):
        (source/Path(name).name).write_bytes((ROOT/name).read_bytes())
    receipt=dict(output=str(root),phase='running',bot=str(binary),bot_sha256=paired.digest(binary),audit=checks,
        single_arm=True,turns=6,quick_reuse=False,local_only=True)
    def persist():paired.write(latest,receipt);paired.write(root/'session.json',receipt)
    persist();print(json.dumps(receipt),flush=True)
    command=[sys.executable,str(ROOT/'paired_comparison.py'),'run','--output',str(root),'--bot',str(binary),
        '--dosbox',str(package/'dosbox/DOSBox.exe'),'--base-config',str(package/'dosbox-base.conf'),
        '--game-dir',str(package/'game'),'--glyph-template',str(package/'comparison-glyphs.json'),
        '--background-window','--max-seconds','600','--stall-seconds','300']
    try:
        batch.set_awake(True)
        with (root/'runner.log').open('w') as log:process=subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
        result=paired.read(root/'jobs/start-01-B/result.json')
        path=next((root/'jobs/start-01-B/attempt/episodes').glob('*/events.jsonl'))
        events=[json.loads(line) for line in path.read_text().splitlines()]
        inside=False;inputs=0
        for event in events:
            if event['type']=='unit_readiness_wait':inside=True
            elif event['type']=='unit_readiness_result':inside=False
            elif inside and event['type']=='input_sent':inputs+=1
        waits=[e for e in events if e['type']=='unit_readiness_wait'];ends=[e for e in events if e['type']=='unit_readiness_result']
        errors=[e for e in events if e['type'] in ('control_error','input_retry_stalled')]
        summary=result['summary']
        receipt.update(phase='finished',exit_code=process.returncode,reason=result['reason'],completed_turns=summary.get('completed_turns'),
            horizon_exact=summary.get('horizon_exact'),waits=len(waits),wait_outcomes=ends,inputs_during_wait=inputs,roster_refreshes=sum(e['type']=='city_roster_refreshed' for e in events),attacker_waits=sum(e['type']=='attacker_wait' for e in events),
            control_failures=len(errors),quick_reads=sum(e['type']=='selection_quick_verified' for e in events),
            passed=result['reason']=='turn_limit' and summary.get('horizon_exact') is True and not errors and inputs==0,
            live_wait_covered=bool(waits),finished=datetime.now(timezone.utc).isoformat())
        persist();print(json.dumps(receipt),flush=True)
    except BaseException as exc:
        receipt.update(phase='needs_attention',error=repr(exc));persist();raise
    finally:batch.set_awake(False)


if __name__=='__main__':main()

