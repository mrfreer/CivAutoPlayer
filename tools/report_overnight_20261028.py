"""Audit the completed local overnight soak without changing games or training."""
from pathlib import Path
from collections import Counter,deque
import json,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from capture_objective import Tracker


def main():
    session=json.loads((ROOT/'build/attacking-12hour-session.json').read_text());root=Path(session['output'])
    assert root.name=='attacking-12hour-20261028T030320Z' and session['phase']=='finished'
    runs=[];events_total=Counter();captures=[];timeouts=[];enter_contexts=Counter();prompts=Counter()
    for resultpath in sorted(root.glob('worker-*/trials/attempt-*/result.json')):
        result=json.loads(resultpath.read_text());summary=result.get('summary') or {}
        metas=list((resultpath.parent/'episodes').glob('*/metadata.json'))
        assert len(metas)==1,(str(resultpath),len(metas))
        episode=metas[0].parent;meta=json.loads(metas[0].read_text())
        if not summary:summary=json.loads((episode/'summary.json').read_text())
        counts=summary.get('counts',{});events_total.update(counts)
        tracker=Tracker();last_wait=None;milestones={};recent=deque(maxlen=10);last_guard=None
        with (episode/'events.jsonl').open() as stream:
            for line in stream:
                event=json.loads(line);tracker.event(event);kind=event['type']
                if kind=='unit_readiness_wait':last_wait=event
                if kind=='input_retry_stalled':
                    last_guard=event;enter_contexts[str(event.get('context',['unknown'])[0])]+=1
                if kind=='emissary_prompt_input':prompts['advanced' if event.get('prompt_advanced') is True else 'not_verified']+=1
                if kind=='observation' and event.get('periodic',True) and event.get('observation'):
                    o=event['observation'];tick=o.get('native_turn');n=o['metrics']['cities']
                    for target in (2,4,6):
                        if n>=target and target not in milestones:milestones[target]=tick
                recent.append({k:v for k,v in event.items() if k not in ('observation','raw_own_unit_slots_hex')})
        status=tracker.status()
        row=dict(worker=resultpath.parents[2].name,attempt=resultpath.parent.name,episode=str(episode),
            run_id=meta['run_id'],profile=meta.get('bot_profile'),reason=result['reason'],
            outcome=result['outcome'],turns=result.get('completed_turns',0),max_cities=summary.get('max_cities',0),
            final=summary.get('final'),city_milestones=milestones,counts=counts,captures=status['captures'],
            two_city_retention_goal=status['two_city_retention_goal'],guard=last_guard,
            recent_events=list(recent) if result['reason'] not in ('defeat','batch_time_limit') else [])
        runs.append(row)
        for c in status['captures']:captures.append(dict(run_id=row['run_id'],profile=row['profile'],episode=str(episode),**c))
        if result['reason']=='unit_readiness_timeout':
            panel=(last_wait or {}).get('panel',[]);selector=(last_wait or {}).get('selector',{})
            timeouts.append(dict(run_id=row['run_id'],profile=row['profile'],episode=str(episode),turns=row['turns'],
                panel=panel,unit_type=panel[1] if len(panel)>1 else None,selector=selector,last_wait=last_wait))
    reasons=Counter(r['reason'] for r in runs)
    censored=[r for r in runs if r['reason'] in ('batch_time_limit','user_stop','time_limit','memory_reserve','disk_reserve')]
    technical=[r for r in runs if r['outcome']=='technical_failure' and r not in censored]
    report=dict(batch=str(root),session_finished=session['finished'],stop_reason=session.get('stop_reason'),
        attempts=len(runs),completed_native_turns=sum(r['turns'] for r in runs),
        endings=dict(reasons),confirmed_defeats=sum(r['outcome']=='defeat' for r in runs),
        technical_failures=len(technical),scheduled_or_interrupted=len(censored),
        longest=max(r['turns'] for r in runs),at_least_400_turns=sum(r['turns']>=400 for r in runs),
        max_cities=max(r['max_cities'] for r in runs),city_maxima=dict(Counter(r['max_cities'] for r in runs)),
        reached_two_cities=sum(r['max_cities']>=2 for r in runs),reached_four_cities=sum(r['max_cities']>=4 for r in runs),
        captures=captures,runs_with_captures=len({c['run_id'] for c in captures}),
        multi_capture_games=sum(len(r['captures'])>=2 for r in runs),
        two_city_retention_goals=sum(r['two_city_retention_goal'] for r in runs),
        readiness_timeout_units=dict(Counter(t['unit_type'] for t in timeouts)),
        readiness_timeout_selectors=dict(Counter(str((t['selector'].get('owner'),t['selector'].get('displayed'))) for t in timeouts)),
        readiness_timeouts=timeouts,enter_contexts=dict(enter_contexts),emissary_inputs=dict(prompts),
        event_counts=dict(events_total),runs=runs,
        limits='Independent fresh maps with unequal personality counts; no causal policy/profile comparison. End-of-window stops are censored. Capture evidence is decoded ownership transfer, not independent combat proof. No automatic training or uploads. Positive-move Settler panels at readiness timeout suggest over-restrictive gating, but do not establish which selector addresses are valid outside the observed military-selection states.')
    (ROOT/'build/overnight-20261028-analysis.json').write_text(json.dumps(report,indent=2))
    (root/'OVERNIGHT_ANALYSIS.json').write_text(json.dumps(report,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k not in ('runs','readiness_timeouts','captures','event_counts')},indent=2))
    print('CAPTURES',json.dumps(captures))


if __name__=='__main__':main()
