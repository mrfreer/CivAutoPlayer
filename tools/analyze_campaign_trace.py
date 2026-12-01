"""Extract input/slot transitions around a tracked campaign unit; no game input."""
import argparse
import json
from pathlib import Path


def analyze(root, uid=24):
    runs=[]
    for path in sorted(root.glob('jobs/*/attempt/episodes/*/events.jsonl')):
        events=[json.loads(line) for line in path.read_text().splitlines()]
        traces=[];previous=None
        for event in events:
            if event['type']!='campaign_state_trace':continue
            slot=next((s for s in event['evidence']['slots'] if s['unit_id']==uid),None)
            if slot is None:continue
            state=(slot['raw_hex'],slot['decoded'] is not None)
            if state==previous and event['stage']=='refresh':continue
            previous=state
            traces.append(dict(sequence=event['sequence'],turn=event['turn'],time=event['time'],
                native_turn=event['evidence']['native_turn'],stage=event['stage'],
                input_unit=event.get('unit_id'),key=event.get('key'),slot=slot,
                selector_hex=event['evidence']['selector_hex'],
                nearby_foreign_units=event['evidence']['nearby_foreign_units'],
                screenshot=event.get('screenshot')))
        first_absence=next((i for i,e in enumerate(traces) if e['slot']['decoded'] is None),None)
        runs.append(dict(job=path.parents[3].name,source=str(path),
            trace_count=len(traces),first_absence=traces[first_absence] if first_absence is not None else None,
            failure_window=traces[max(0,first_absence-8):first_absence+5] if first_absence is not None else traces[-8:],
            withdrawals=[e for e in events if e['type']=='campaign_withdrawal'],
            trace_errors=[e for e in events if e['type']=='campaign_trace_unavailable']))
    return dict(unit_id=uid,runs=runs,limits='Raw-slot transitions and inputs are evidence, not a combat verdict. First absence may be transient; inspect later traces and screenshots.')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('root',type=Path);ap.add_argument('--unit',type=int,default=24)
    args=ap.parse_args();report=analyze(args.root,args.unit)
    output=args.root/f'unit-{args.unit}-trace-analysis.json'
    output.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(output)
    for r in report['runs']:
        e=r['first_absence']
        print(r['job'],'traces',r['trace_count'],'errors',len(r['trace_errors']),
              'first absence',None if e is None else (e['turn'],e['sequence'],e['stage'],e['slot']['raw_hex']))
