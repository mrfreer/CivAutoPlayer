"""Opt-in reckless land offense. Identity and input checks stay in the controller."""
import navigation
import terrain

PROFILE='berzerker'
BUILD_ORDER=('Armor','Artillery','Cannon','Knights','Chariot','Catapult','Legion',
             'Cavalry','Mech. Inf.','Riflemen','Musketeers','Phalanx','Militia')


def choose_build(names):
    return next((name for name in BUILD_ORDER if name in names),None)


def attack_step(snapshot, me, unit, world, blocked_edges=()):
    """Attack the nearest reachable observed rival, regardless of diplomacy/odds."""
    if unit.get('attack',0)<=0 or unit.get('moves',0)<=0:return None
    here=(unit['x'],unit['y'])
    targets={(c['x'],c['y']) for c in snapshot.cities() if c['owner']!=me
             and snapshot.explored(me,c['x'],c['y'])}
    targets.update((u['x'],u['y']) for u in snapshot.units() if u['civ']!=me
                   and snapshot.explored(me,u['x'],u['y']))
    class KnownLand:
        def is_land(self,x,y):
            return snapshot.explored(me,x,y) and world.is_land(x,y)
    for target in sorted(targets,key=lambda p:(terrain.dist(here,p),p)):
        step=navigation.next_step(KnownLand(),here,target,blocked_edges=blocked_edges)
        if step is not None:return step,target
    return None
