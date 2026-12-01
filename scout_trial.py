"""Scout milestones from observed local evaluation events, with censored checkpoints."""
def summarize(events,marks=(10,20,50,100)):
    orders=[];scouts=set();observations={};known={};first_out=None;second=None;third=None
    for event in events:
        turn=event.get('turn',0)
        if event.get('type')=='exploration_order':
            orders.append(event);scouts.add(event['unit_id'])
        if event.get('type')=='explorer_assigned':scouts.add(event['unit_id'])
        if event.get('type')=='exploration_review':known[turn]=event['known_tiles']
        if event.get('type')=='observation' and event.get('periodic',True) and event.get('observation'):
            obs=event['observation'];metrics=obs.get('metrics',{});observations[turn]=metrics
            cities={(c['x'],c['y']) for c in obs.get('cities',[])}
            if first_out is None and any(u['id'] in scouts and (u['x'],u['y']) not in cities for u in obs.get('units',[])):
                first_out=turn
            if metrics.get('cities',0)>=2 and second is None:second=turn
            if metrics.get('cities',0)>=3 and third is None:third=turn
    checkpoints={}
    initial_known=known[min(known)] if known else None
    for mark in marks:
        mt=max((t for t in observations if mark-2<=t<=mark),default=None)
        kt=max((t for t in known if mark-2<=t<=mark),default=None)
        checkpoints[str(mark)]=dict(observation_turn=mt,metrics=observations.get(mt),
            known_tiles=known.get(kt),new_tiles=known[kt]-initial_known if kt is not None else None)
    return dict(first_scout_order_turn=min((e['turn'] for e in orders),default=None),
        first_scout_observed_outside_city_turn=first_out,second_city_turn=second,third_city_turn=third,
        exploration_orders=len(orders),distinct_order_origins=len({tuple(e['origin']) for e in orders}),
        initial_known_tiles=initial_known,final_known_tiles=known[max(known)] if known else None,
        checkpoints=checkpoints,note='Turns since matched load; missing horizon checkpoints are censored, not zero.')
