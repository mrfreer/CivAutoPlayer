"""Opt-in Monarchy timing experiment using conservative observed surpluses.

Food/shields in city records are stored stocks, not per-turn yields. Infer
surpluses only from adjacent turns with unchanged population and home roster;
shield observations additionally require unchanged production and no reset.
Potential tile gains under Monarchy are deliberately credited as zero. This
is a testable lower-bound proxy, not a complete city economy simulation.
"""
from collections import deque

VERSION='observed_surplus_monarchy_v1'
VARIANT='monarchy_affordability'
DELAY_VARIANT='monarchy_delay_15'
DELAY_TURNS=15
EXEMPT={'Diplomat','Caravan'}
SAMPLES=2
MARGIN=1


def permits(variant,turn,available_turn,ready):
    if variant==VARIANT:return ready
    if variant==DELAY_VARIANT:return turn>=available_turn+DELAY_TURNS
    return True


class Economy:
    def __init__(self):
        self.history={}

    def observe(self,s,me,turn):
        units=s.units(me);cities=s.cities(me)
        expected=s.short('unit_counts',me) if hasattr(s,'short') else len(units)
        complete=expected==len(units)
        current=set()
        for city in cities:
            key=(city['id'],city['x'],city['y']);current.add(key)
            home=sorted((u['id'],u['type']) for u in units if u.get('home')==city['id'])
            row=dict(turn=turn,size=city['size'],food=city['food'],shields=city['shields'],
                     production=city['production'],disorder=city['disorder'],home=home,
                     complete=complete)
            history=self.history.setdefault(key,deque(maxlen=7))
            if history and history[-1]['turn']==turn:history[-1]=row
            else:history.append(row)
        self.history={key:value for key,value in self.history.items() if key in current}

    def review(self,s,me,turn,threatened=()):
        self.observe(s,me,turn);threatened=set(threatened);rows=[]
        for city in s.cities(me):
            key=(city['id'],city['x'],city['y']);history=list(self.history[key]);now=history[-1]
            food=[];shields=[]
            for before,after in zip(history,history[1:]):
                stable=(after['turn']==before['turn']+1 and before['size']==after['size']==now['size']
                    and before['home']==after['home']==now['home'] and before['complete'] and after['complete']
                    and not before['disorder'] and not after['disorder'])
                if not stable:continue
                food.append(after['food']-before['food'])
                delta=after['shields']-before['shields']
                if before['production']==after['production']==now['production'] and delta>=0:
                    shields.append(delta)
            settlers=sum(kind=='Settlers' for _,kind in now['home'])
            # Include Settlers in shield support conservatively, alongside all
            # other non-exempt units; food support also rises by one each.
            supported=sum(kind not in EXEMPT for _,kind in now['home'])
            extra_shields=min(supported,now['size'])
            food_floor=min(food[-SAMPLES:]) if len(food)>=SAMPLES else None
            shield_floor=min(shields[-SAMPLES:]) if len(shields)>=SAMPLES else None
            reasons=[]
            if not now['complete']:reasons.append('incomplete_unit_roster')
            if city['id'] in threatened:reasons.append('nearby_enemy')
            if city['disorder']:reasons.append('disorder')
            if food_floor is None or shield_floor is None:reasons.append('insufficient_stable_samples')
            if food_floor is not None and food_floor-settlers<MARGIN:reasons.append('food_margin')
            if shield_floor is not None and shield_floor-extra_shields<MARGIN:reasons.append('shield_margin')
            rows.append(dict(city=city['name'],city_id=city['id'],location=[city['x'],city['y']],
                ready=not reasons,reasons=reasons,observed_food_floor=food_floor,observed_shield_floor=shield_floor,
                additional_settler_food=settlers,additional_shield_support_estimate=extra_shields,
                food_after_estimate=None if food_floor is None else food_floor-settlers,
                shields_after_estimate=None if shield_floor is None else shield_floor-extra_shields,
                food_samples=len(food),shield_samples=len(shields),unit_roster_complete=now['complete']))
        return dict(ready=bool(rows) and all(row['ready'] for row in rows),cities=rows,
                    policy=VERSION,margin=MARGIN,credited_tile_gain=0)


def summarize(events,horizon):
    observations={};choices=[];readiness=[];upkeep=[]
    for e in events:
        turn=e.get('turn',0)
        if not 1<=turn<=horizon:continue
        if e.get('type')=='observation' and e.get('periodic',True) and e.get('observation'):
            observations[turn]=e['observation']
        if e.get('type')=='government_choice':choices.append(e)
        if e.get('type')=='monarchy_readiness':readiness.append(e)
        if e.get('type')=='suspected_upkeep_loss':upkeep.append(e)
    rows=sorted(observations.items())
    if not rows:return dict(observed_turns=0)
    first,last=rows[0][1],rows[-1][1];previous=None;births=food_declines=0;shield_accumulation=0
    for turn,obs in rows:
        if previous:
            previous_turn,before=previous
            if turn==previous_turn+1:
                old_units={(u['id'],u['type']) for u in before['units']}
                births+=sum(u['type']=='Settlers' and (u['id'],u['type']) not in old_units for u in obs['units'])
                old={(c['id'],c['x'],c['y']):c for c in before['cities']}
                for c in obs['cities']:
                    b=old.get((c['id'],c['x'],c['y']))
                    if not b or b['size']!=c['size']:continue
                    food_declines+=c['food']<b['food']
                    if b['production']==c['production'] and c['shields']>=b['shields']:
                        shield_accumulation+=c['shields']-b['shields']
        previous=turn,obs
    return dict(observed_turns=len(rows),last_observed_turn=rows[-1][0],
        monarchy_known_turn=next((t for t,o in rows if 'Monarchy' in o['techs']),None),
        monarchy_turn=next((t for t,o in rows if o['government']=='Monarchy'),None),
        anarchy_turns=sum(o['government']=='Anarchy' for _,o in rows),
        despotism_turns=sum(o['government']=='Despotism' for _,o in rows),
        monarchy_turns=sum(o['government']=='Monarchy' for _,o in rows),
        final_government=last['government'],cities_final=len(last['cities']),
        population_final=sum(c['size'] for c in last['cities']),
        technology_gain=len(set(last['techs'])-set(first['techs'])),gold_final=last['gold'],
        newly_observed_settlers=births,suspected_upkeep_losses=len(upkeep),
        stable_size_food_decline_observations=food_declines,
        observed_shield_accumulation_excluding_resets=shield_accumulation,
        disorder_city_turns=sum(sum(c['disorder'] for c in o['cities']) for _,o in rows),
        readiness_reviews=len(readiness),ready_reviews=sum(e['ready'] for e in readiness),
        government_choices=choices,
        limits='Settler appearances and upkeep losses are observations/heuristics, not confirmed production or loss causes. Shield resets and population changes are excluded; food declines are not proven starvation.')
