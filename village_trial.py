"""Tribal-village experiment metrics, indexed by elapsed native turns."""
from collections import Counter


def summarize(events,horizon):
    rows={};seen=set();visits={};outcomes={};plans=inputs=priority=0;missing=set();notices=Counter()
    for e in events:
        kind=e.get('type')
        if kind=='observation' and e.get('periodic',True) and e.get('observation'):
            o=e['observation'];elapsed=o.get('clock',{}).get('elapsed_turns')
            if type(elapsed) is int and 0<=elapsed<=horizon:rows[elapsed]=o
        elapsed=e.get('elapsed_turns')
        if kind=='exploration_order' and e.get('village_priority') and 0<=e.get('turn',1)-1<horizon:priority+=1
        if type(elapsed) is not int or not 0<=elapsed<=horizon:continue
        if kind=='tribal_hut_seen':seen.add(tuple(e['location']))
        elif kind=='tribal_hut_entry_order':plans+=1
        elif kind=='tribal_hut_entry_input':inputs+=1
        elif kind=='tribal_hut_visit':visits[e['visit_id']]=e
        elif kind=='tribal_hut_outcome':outcomes[e['visit_id']]=e
        elif kind=='tribal_hut_unit_missing':missing.add(e['unit_id'])
        elif kind=='tribal_hut_notice':notices[e['outcome']]+=1
    confirmed={key for key,e in visits.items() if e['confirmed_contact']}
    confirmed.update(key for key,e in outcomes.items() if e['confirmed_contact'])
    final=rows[max(rows)] if rows else None
    return dict(first_visit_elapsed=min((e['elapsed_turns'] for e in visits.values()),default=None),
        hut_sightings=len(seen),entry_plans=plans,entry_inputs=inputs,priority_orders=priority,
        arrivals_at_hut_locations=len(visits),confirmed_contacts=len(confirmed),
        settled_outcomes=len(outcomes),unsettled_visits=len(set(visits)-set(outcomes)),
        notices=dict(notices),unit_missing_after_visit=len(missing),
        associated_gold_delta=sum(e['changes'].get('gold_delta',0) for e in outcomes.values()),
        associated_new_technologies=sorted({t for e in outcomes.values() for t in e['changes'].get('new_technologies',[])}),
        associated_new_units=[u for e in outcomes.values() for u in e['changes'].get('new_units',[])],
        associated_new_cities=sorted({tuple(sq) for e in outcomes.values() for sq in e['changes'].get('new_cities',[])}),
        final_elapsed=max(rows) if rows else None,final_metrics=final['metrics'] if final else None,
        final_native_year=final['year'] if final else None,
        limits='Plans/inputs are not confirmed visits. Cached-location arrivals need visible-hut or notice evidence. Resource changes can include ordinary income/research; missing units are not confirmed combat deaths.')
