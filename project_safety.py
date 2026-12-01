"""Conservative, auditable exceptions to preserving invested projects."""
import terrain


def emergency(city, nearby, defenders):
    here=(city.get('x',0),city.get('y',0))
    # Ship presence alone is not evidence of an immediate landed assault.
    ground=[e for e in nearby if e.get('type') in {
        'Militia','Phalanx','Legion','Cavalry','Chariot','Catapult','Knights',
        'Musketeers','Riflemen','Mech. Inf.','Cannon','Artillery','Armor'}]
    immediate=[e for e in ground if terrain.dist(here,(e.get('x',here[0]),e.get('y',here[1])))
               <= (2 if not defenders else 1)]
    attack=sum(e.get('attack',1)*(1.5 if e.get('veteran') else 1) for e in immediate)
    defence=sum(d.get('defence',0)*(1.5 if d.get('fortified') else 1)
                *(1.5 if d.get('veteran') else 1) for d in defenders)
    urgent=bool(immediate) and (not defenders or attack > 1.25*defence)
    return dict(override=urgent, reason='immediate_ground_strength_exceeds_garrison' if urgent
                else 'no_demonstrated_survival_emergency', enemy_attack=attack,
                garrison_defence=defence, immediate_ground_units=len(immediate),
                invested_shields=city.get('shields',0), assessment='screening_heuristic_not_combat_odds')


def completion(shields, previous_shields, code, previous_code, turn, switch=None):
    """A recent commanded switch's bank drop is not a completed build."""
    if previous_shields is None or shields >= previous_shields:
        return False
    if switch and turn-switch['turn'] <= 2 and code == switch['to']:
        return False
    return code == previous_code
