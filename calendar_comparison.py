"""Compare own-empire observations at an identical native calendar year."""

def timeline(events,horizon=100):
    years={}
    for e in events:
        o=e.get('observation')
        if (e.get('type')=='observation' and e.get('periodic',True) and o
                and 1<=e.get('turn',0)<=horizon and type(o.get('year')) is int):
            years[o['year']]=dict(bot_turn=e['turn'],observation=o)
    return years


def compare(a,b,horizon=100):
    arms={'A':timeline(a,horizon),'B':timeline(b,horizon)}
    common=set(arms['A'])&set(arms['B'])
    if not common:return dict(comparable=False,reason='no_shared_native_calendar_year')
    year=max(common);rows={}
    for arm,years in arms.items():
        at=years[year];o=at['observation']
        rows[arm]=dict(bot_turn=at['bot_turn'],metrics=o.get('metrics',{}),government=o.get('government'),
            initial_year=min(years),final_year=max(years),
            monarchy_known_year=min((y for y,r in years.items() if 'Monarchy' in r['observation'].get('techs',[])),default=None),
            monarchy_observed_year=min((y for y,r in years.items() if r['observation'].get('government')=='Monarchy'),default=None))
    return dict(comparable=True,year=year,arms=rows,
                limits='Latest exact calendar year observed in both arms within their bot-turn budgets; matching elapsed calendar time does not remove stochastic or pre-intervention differences.')


def before_monarchy(a,b,horizon=100):
    years=[timeline(events,horizon) for events in (a,b)]
    known=[year for arm in years for year,row in arm.items()
           if 'Monarchy' in row['observation'].get('techs',[])]
    if not known:return dict(comparable=False,reason='no_monarchy_opportunity_observed')
    boundary=min(known)
    def earlier(events):
        return [e for e in events if e.get('observation') and
                type(e['observation'].get('year')) is int and e['observation']['year']<boundary]
    result=compare(earlier(a),earlier(b),horizon)
    result['before_first_monarchy_known_year']=boundary
    return result
