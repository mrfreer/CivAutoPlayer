"""Opt-in sustained army budget; a production request is not a deployed army."""
import production
import unit_roster

VARIANT='sustained_army'
ATTACKER_TARGET=4
ESCORT_TARGET=2


def plan(cities,units,queued,needs,capacities,threatened=(),excluded=()):
    """Count living/queued troops once, keep guards, choose one quiet producer."""
    excluded=set(excluded);threatened=set(threatened)
    usable=[u for u in units if u['id'] not in excluded and unit_roster.usable(u)]
    by_city={c['id']:[u for u in usable if (u['x'],u['y'])==(c['x'],c['y'])] for c in cities}
    positions={(c['x'],c['y']) for c in cities}
    attackers=sum(u['type'] in production.ATTACKERS for u in usable)
    escorts=sum(u['type'] in production.DEFENDERS and (u['x'],u['y']) not in positions for u in usable)
    queued_attackers=sum(name in production.ATTACKERS for name in queued.values())
    queued_escorts=0
    eligible=[]
    for c in cities:
        guards=sum(u['type'] in production.DEFENDERS for u in by_city[c['id']])
        need=needs.get(c['id'],2)
        escorts+=max(0,guards-need)
        if queued.get(c['id']) in production.DEFENDERS and guards>=need:queued_escorts+=1
        support=sum(u.get('home')==c['id'] for u in units)
        if (c['size']>=2 and not c.get('disorder') and c['id'] not in threatened
                and guards>=need and support<capacities[c['id']]):
            eligible.append(c)
    role=('attacker' if attackers+queued_attackers<ATTACKER_TARGET else
          'escort' if escorts+queued_escorts<ESCORT_TARGET else None)
    # Size is only a production-capacity proxy, not measured shield income.
    producer=min(eligible,key=lambda c:(-c['size'],c['id'])) if eligible and role else None
    return dict(version='sustained_army_v1',role=role,producer=producer['id'] if producer else None,
        attackers=attackers,queued_attackers=queued_attackers,escorts=escorts,queued_escorts=queued_escorts,
        attacker_target=ATTACKER_TARGET,escort_target=ESCORT_TARGET,
        eligible_producers=[c['id'] for c in eligible],
        limits='Surplus guards and field defenders are escort candidates, not verified arrivals. '
               'Production requests do not prove completion, recruitment, deployment or captures.')
