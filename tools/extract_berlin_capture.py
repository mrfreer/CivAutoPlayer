"""Read the successful fresh-game capture without inferring unobserved combat."""
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]
analysis=json.loads((ROOT/'build/stopped-defense-batch-analysis.json').read_text())
capture=analysis['observed_captures'][0];run=next(r for r in analysis['runs'] if r['run_id']==capture['run_id']);folder=Path(run['directory'])
events=[json.loads(line) for line in (folder/'events.jsonl').read_text().splitlines()]
observations=[e for e in events if e['type']=='observation' and e.get('periodic',True) and e.get('observation')]
after=next(e for e in observations if any(c['name']=='Berlin' for c in e['observation']['cities']))
before=[e for e in observations if e['sequence']<after['sequence']][-1]
tick=after['observation']['native_turn']
kinds={'campaign_planned','campaign_launched','campaign_attack_order','opportunistic_assault_selected','surprise_treaty_break_order','campaign_capture_observed','capture_security_started','campaign_city_secured','reinforcement_arrival'}
actions=[e for e in events if e['type'] in kinds and before['turn']-15<=e.get('turn',0)<=after['turn']+15]
for e in actions:
    print(json.dumps({k:v for k,v in e.items() if k not in ('schema_version','run_id')},ensure_ascii=False))
report=dict(run_id=run['run_id'],profile=run['profile'],native_capture_tick=tick,year=after['observation']['year'],
    before=before['observation']['metrics'],after=after['observation']['metrics'],actions=actions,
    capture={'city':'Berlin','previous_owner':capture['previous_owner'],'new_owner':capture['new_owner'],'location':capture['city_key'][1:]},
    army_before=[dict(id=u['id'],type=u['type'],position=[u['x'],u['y']],veteran=u.get('veteran')) for u in before['observation']['units'] if u['type'] not in ('Settlers','Diplomat','Caravan')],
    basis='Decoded ownership transfer corroborated by recorded campaign events; no replayable game seed or independent combat video.')
(ROOT/'build/berlin-capture-playbook.json').write_text(json.dumps(report,indent=2))
print(json.dumps({k:v for k,v in report.items() if k not in ('actions','army_before')},indent=2))
