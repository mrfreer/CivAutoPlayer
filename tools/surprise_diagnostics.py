"""Read-only eligibility explanations for local diagnostic tests."""


def eligibility_report(snapshot, me, distance):
    """Explain each gate without consuming a random roll or altering policy."""
    attackers=[u for u in snapshot.units(me) if u.get('attack',0)>=3
               and u['type'] not in ('Settlers','Diplomat')]
    mobile=[u for u in attackers if u.get('moves',0)>0]
    cities=snapshot.cities();rivals=[];adjacent=[]
    for rival in range(1,8):
        if rival==me:continue
        own=[c for c in cities if c['owner']==rival]
        known=[c for c in own if snapshot.explored(me,c['x'],c['y'])]
        pairs=[(distance((u['x'],u['y']),(c['x'],c['y'])),u,c) for u in mobile for c in known]
        nearest=min((d for d,_,_ in pairs),default=None)
        peace=bool(snapshot.diplomacy(me,rival).get('peace'))
        reasons=[]
        if not peace:reasons.append('no_signed_peace')
        if not attackers:reasons.append('no_offensive_units')
        elif not mobile:reasons.append('no_mobile_attackers')
        if not known:reasons.append('no_explored_rival_city')
        elif nearest is None or nearest>6:reasons.append('no_mobile_attacker_within_six')
        rivals.append(dict(rival=rival,peace=peace,cities=len(own),explored_cities=len(known),
                           nearest_mobile_attacker=nearest,eligible=not reasons,reasons=reasons))
        if peace:
            adjacent.extend(dict(rival=rival,unit_id=u['id'],unit_type=u['type'],
                                 origin=[u['x'],u['y']],city_id=c['id'],target=[c['x'],c['y']])
                            for d,u,c in pairs if d==1)
    return dict(offensive_units=len(attackers),mobile_attackers=len(mobile),rivals=rivals,
                adjacent_peaceful_targets=adjacent)


