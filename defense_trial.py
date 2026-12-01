"""Opt-in ranking of an unchanged set of eligible reinforcement targets."""
VERSION='learned_reinforcement_priority_v1'
VARIANT='learned_defense_priority'

def valid_start(cities):return len(cities)>=3

def choose(candidates,predictions=(),enabled=False):
    """Keep empty cities first. Learned scores only reorder equal-priority needs."""
    if not candidates:return None,dict(available=False,reason='no_eligible_target')
    baseline=min(candidates,key=lambda r:(r['empty_priority'],r['distance'],r['index']))
    scores={tuple(p['city_key']):p['score'] for p in predictions if p.get('available')}
    available=all(tuple(r['key']) in scores for r in candidates)
    selected=min(candidates,key=lambda r:(r['empty_priority'],-scores[tuple(r['key'])],r['distance'],r['index'])) if enabled and available else baseline
    evidence=dict(available=available,enabled=enabled,baseline_target=baseline['key'],selected_target=selected['key'],
        changed=selected['key']!=baseline['key'],candidates=[dict(city_key=r['key'],empty_priority=r['empty_priority'],distance=r['distance'],score=scores.get(tuple(r['key']))) for r in candidates],
        reason='learned_risk_ranking' if enabled and available else 'current_nearest_empty_first')
    return selected,evidence

def summarize(events,horizon):
    choices=[e for e in events if e['type']=='learned_reinforcement_choice' and 0<=e.get('elapsed_turns',-1)<horizon]
    departures=[e for e in events if e['type']=='reinforcement_departure' and 0<=e.get('turn',1)-1<horizon]
    arrivals=[e for e in events if e['type']=='reinforcement_arrival' and 0<=e.get('turn',1)-1<=horizon]
    rows={e['observation']['clock']['elapsed_turns']:e['observation'] for e in events if e['type']=='observation' and e.get('periodic',True) and (e.get('observation') or {}).get('clock') and 0<=e['observation']['clock']['elapsed_turns']<=horizon}
    transfers=[];last=None
    for tick,obs in sorted(rows.items()):
        danger=obs.get('city_danger',{})
        if not danger.get('available'):continue
        owners={(c['id'],c['x'],c['y']):c['owner'] for c in danger['world_cities']}
        if last:
            for k,owner in owners.items():
                if k in last and owner!=last[k] and obs['civ'] in (owner,last[k]):transfers.append(dict(city_key=k,elapsed_turns=tick,gained=owner==obs['civ']))
        last=owners
    return dict(choices=len(choices),choices_with_scores=sum(e['available'] for e in choices),
        choices_with_multiple_targets=sum(len(e['candidates'])>1 for e in choices),changed_choices=sum(e['changed'] for e in choices),
        reinforcement_departures=len(departures),reinforcement_arrivals=len(arrivals),ownership_transfers=transfers,
        final_metrics=rows[max(rows)]['metrics'] if rows else None,
        final_elapsed=max(rows) if rows else None,
        limitations='Ownership transfers are capture evidence; destruction/unknown disappearances are separate. Input and departure records are not arrivals or survival gains.')
