"""Opt-in research recovery for matched saved-start experiments."""
VERSION='research_budget_recovery_v1'
SCIENCE_FLOOR=20
RESERVE=100
QUIET_TURNS=3


def summarize(events,horizon):
    """Per-observed-turn metrics, independent of extra menu observations."""
    rows={};interventions=[];verified=[]
    for event in events:
        if event.get('type')=='research_budget_intervention':interventions.append(event)
        if event.get('type')=='research_budget_result':verified.append(event)
        if event.get('type')=='observation' and event.get('observation') and 1<=event.get('turn',0)<=horizon:
            rows[event['turn']]=event['observation']
    values=[rows[t] for t in sorted(rows)]
    if not values:return dict(observed_turns=0,interventions=len(interventions))
    start,end=values[0],values[-1]
    return dict(observed_turns=len(values),first_observed_turn=min(rows),last_observed_turn=max(rows),science_zero_turns=sum(o.get('science')==0 for o in values),
                mean_science=sum(o.get('science',0) for o in values)/len(values),
                underfloor_with_reserve_turns=sum(o.get('science',0)<SCIENCE_FLOOR and o.get('gold',0)>=RESERVE for o in values),
                technology_gain=len(set(end.get('techs',[]))-set(start.get('techs',[]))),
                gold_initial=start.get('gold'),gold_final=end.get('gold'),gold_min=min(o.get('gold',0) for o in values),
                disorder_turns=sum(any(c.get('disorder') for c in o.get('cities',[])) for o in values),
                disorder_city_turns=sum(sum(bool(c.get('disorder')) for c in o.get('cities',[])) for o in values),
                cities_initial=len(start.get('cities',[])),cities_final=len(end.get('cities',[])),
                interventions=len(interventions),verified_interventions=sum(e.get('verified') is True for e in verified),
                rejected_interventions=sum(e.get('verified') is False for e in verified))


def choose(*,tax,lux,gold,funds_low,rioting,quiet_turns,burn=0):
    """One ordinary rate-menu adjustment; no changes to city/production policy.

    Preserve luxuries while a city riots. Spend a treasury reserve to restore
    science via lower taxes, or reduce luxuries after a short quiet period.
    This is a testable policy, not a proven optimal allocation.
    """
    if (not all(type(n) is int and 0<=n<=100 and n%10==0 for n in (tax,lux))
            or tax+lux>100 or type(gold) is not int or gold<0):
        return dict(action=None,reason='invalid_rates_or_treasury')
    science=100-tax-lux
    if science>=SCIENCE_FLOOR:return dict(action=None,reason='research_already_funded')
    reserve=max(RESERVE,6*max(0,burn))
    if not funds_low and gold>=reserve and tax>0:
        target=max(0,tax-10)
        return dict(action='tax',target=target,reason='restore_research_from_reserve',
                    expected_science=100-target-lux,reserve=reserve)
    if not rioting and quiet_turns>=QUIET_TURNS and lux>0:
        target=max(0,lux-10)
        return dict(action='lux',target=target,reason='restore_research_after_quiet',
                    expected_science=100-tax-target,reserve=reserve)
    return dict(action=None,reason='defer_for_treasury_or_disorder',reserve=reserve)
