"""Local stopped-batch analysis; never train on the evaluation batch."""
from pathlib import Path
from collections import Counter
import json,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
session=json.loads((ROOT/'build/attacking-12hour-session.json').read_text());folder=Path(session['output'])
assert session['phase']=='finished'
runs=[];captures=[];losses=[];counts=Counter()
for worker in session['worker_directories']:
    for resultpath in sorted((Path(worker)/'trials').glob('attempt-*/result.json')):
        result=json.loads(resultpath.read_text())
        for meta_path in sorted((resultpath.parent/'episodes').glob('*/metadata.json')):
            meta=json.loads(meta_path.read_text());summary=json.loads((meta_path.parent/'summary.json').read_text())
            row=dict(run_id=meta['run_id'],profile=meta.get('bot_profile'),directory=str(meta_path.parent),declared_split=meta.get('split'),
                reason=result['reason'],outcome=result['outcome'],turns=summary.get('completed_turns',0),max_cities=summary.get('max_cities',0),
                final=summary.get('final'),counts=summary.get('counts',{}),clock=summary.get('game_clock'))
            counts.update(row['counts']);previous=None
            with (meta_path.parent/'events.jsonl').open(encoding='utf-8') as stream:
                for line in stream:
                    event=json.loads(line)
                    if event['type']!='observation' or not event.get('periodic',True) or not event.get('observation'):continue
                    own=event['observation'];telemetry=own.get('city_danger',{})
                    if not telemetry.get('available'):continue
                    world={(c['id'],c['x'],c['y']):c for c in telemetry['world_cities']}
                    if previous:
                        old,oldown=previous
                        for key,city in world.items():
                            if key not in old or old[key]['owner']==city['owner']:continue
                            before=old[key]['owner'];after=city['owner'];me=own['civ']
                            if me not in (before,after):continue
                            oldcity=next((c for c in oldown['cities'] if (c['id'],c['x'],c['y'])==key),None)
                            named=oldcity or next((c for c in own['cities'] if (c['id'],c['x'],c['y'])==key),None)
                            guards=[u for u in oldown['units'] if (u['x'],u['y'])==key[1:] and u.get('defence',0)>0 and u['type'] not in ('Settlers','Diplomat','Caravan')]
                            record=dict(run_id=meta['run_id'],profile=meta.get('bot_profile'),city_key=key,city=named['name'] if named else str(key),
                                year=own['year'],native_turn=own.get('native_turn'),previous_owner=before,new_owner=after,
                                prior_defenders=[u['type'] for u in guards],evidence='decoded_ownership_transition')
                            (captures if after==me else losses).append(record)
                    previous=(world,own)
            runs.append(row)
report=dict(batch=str(folder),session_finished=session.get('finished'),runs=runs,reasons=dict(Counter(r['reason'] for r in runs)),
    outcomes=dict(Counter(r['outcome'] for r in runs)),completed_native_turns=sum(r['turns'] for r in runs),
    longest=max((r['turns'] for r in runs),default=0),max_cities=max((r['max_cities'] for r in runs),default=0),
    observed_captures=captures,observed_losses=losses,counts=dict(counts),
    limits='Independent random maps; not a personality comparison. User-stopped games are censored. Ownership transitions are decoded-memory evidence. Every evaluation game remains held out from training.')
(ROOT/'build/stopped-defense-batch-analysis.json').write_text(json.dumps(report,indent=2))
lines=['# Stopped desktop batch — October 27, 2026','',f"Ten-worker batch stopped by the user. {len(runs)} recorded attempts; {report['completed_native_turns']} completed native game turns in total. Longest attempt: {report['longest']} turns. Largest empire observed: {report['max_cities']} cities.",'',
       '## Endings','',*['- '+k+': '+str(v) for k,v in report['reasons'].items()],'',
       f"Decoded ownership transitions: {len(captures)} cities gained, {len(losses)} cities lost. Absence of a recorded transition does not prove no capture occurred between observations.",'',
       '## Losses','', '| City | Year | Profile | Defenders in preceding observation |','| --- | --- | --- | --- |',
       *[f"| {r['city']} | {r['year']} | {r['profile']} | {', '.join(r['prior_defenders']) or 'None observed'} |" for r in losses],'',
       '## Interpretation','',report['limits'],'',
       'These records can evaluate a learned risk predictor, but cannot train it. Technical exits are not gameplay defeats. A risk model can identify vulnerable cities; better predictions alone do not establish that a changed defense policy improves the empire.']
(ROOT/'DESKTOP_DEFENSE_BATCH_20261027.md').write_text('\n'.join(lines),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k not in ('runs','counts','observed_captures','observed_losses')},indent=2))
print(json.dumps(dict(captures=len(captures),losses=len(losses),top_events=counts.most_common(14))))
