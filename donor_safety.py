"""Experimental reinforcement donor veto; no new production or target ranking."""
from collections import Counter
import production
import campaign

VARIANT='donor_safety'
VERSION='donor_field_strength_v1'
RADIUS=6
LAND_COMBAT=set(production.ATTACKERS)|set(production.DEFENDERS)

def assess(city,unit,units,cities,me,hostile,distance):
    here=(city['x'],city['y'])
    live=next((u for u in units if u['civ']==me and u['id']==unit['id']
               and u['type']==unit['type'] and (u['x'],u['y'])==here),None)
    if live is None:return dict(available=False,veto=True,reason='donor_identity_unverified')
    guards=[u for u in units if u['civ']==me and u['id']!=unit['id'] and u['type'] in production.DEFENDERS and (u['x'],u['y'])==here]
    foreign={(c['x'],c['y']) for c in cities if c['owner']!=me}
    attackers=[u for u in units if u['civ'] in hostile and u['type'] in LAND_COMBAT and u.get('attack',0)>0
               and distance(here,(u['x'],u['y']))<=RADIUS
               and not ((u['x'],u['y']) in foreign and (u.get('fortified') or u.get('sentry')))]
    defence=campaign.strength(guards,defending=True);attack=campaign.strength(attackers)
    return dict(available=True,veto=bool(attackers) and attack>defence,
        reason='approaching_attack_exceeds_remaining_guard' if attackers and attack>defence else 'remaining_guard_passes_field_check',
        radius=RADIUS,remaining_defence=defence,nearby_attack=attack,
        remaining_guards=[dict(id=u['id'],type=u['type']) for u in guards],
        attackers=[dict(civ=u['civ'],id=u['id'],type=u['type'],position=(u['x'],u['y']),attack=u['attack']) for u in attackers],
        limits='Conservative six-square field-strength proxy, not combat odds or a path/arrival prediction; terrain and city walls are not credited.')

def summarize(events,horizon):
    rows=[e for e in events if e['type']=='donor_safety_check' and 0<=e.get('elapsed_turns',-1)<horizon]
    observations={e['observation']['clock']['elapsed_turns']:e['observation'] for e in events if e['type']=='observation'
        and e.get('periodic',True) and (e.get('observation') or {}).get('clock') and 0<=e['observation']['clock']['elapsed_turns']<=horizon}
    key=lambda c:(c['id'],c['x'],c['y'])
    first=observations[min(observations)] if observations else None
    final=observations[max(observations)] if observations else None
    initial={key(c):c['name'] for c in first['cities']} if first else {}
    remaining={key(c) for c in final['cities']} if final else set()
    return dict(checks=len(rows),holds=sum(e['held'] for e in rows),would_veto=sum(e['veto'] for e in rows),
        held_units=sorted({e['unit_id'] for e in rows if e['held']}),
        held_cities=dict(Counter(e['city'] for e in rows if e['held'])),
        unavailable=sum(not e['available'] for e in rows),initial_cities=len(initial),
        retained_initial_cities=len(set(initial)&remaining),missing_initial_cities=[name for k,name in initial.items() if k not in remaining],
        coventry_retained=next((k in remaining for k,name in initial.items() if name=='Coventry'),None),
        final_elapsed=max(observations) if observations else None,
        retention_limit='Presence at the endpoint; a retained city may have been lost and recaptured. Missing cities are not automatically classified as destroyed.')
