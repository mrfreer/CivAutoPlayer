"""Conservative local targets for a city's mobile defensive reserve."""
import terrain

GROUND_COMBAT = {'Militia', 'Phalanx', 'Musketeers', 'Riflemen', 'Mech. Inf.',
                 'Legion', 'Cavalry', 'Chariot', 'Catapult', 'Knights',
                 'Cannon', 'Artillery', 'Armor'}


def targets(unit, cities, enemies, all_cities, world):
    """Rank nearby hostile field stacks; no city assault or long pursuit.

    Strength is a conservative screening heuristic, not combat odds.
    Callers supply only civilizations with no peace treaty.
    """
    here = (unit['x'], unit['y'])
    occupied_cities = {(c['x'], c['y']) for c in all_cities}
    result = []
    for sq in {(e['x'], e['y']) for e in enemies if e['type'] in GROUND_COMBAT}:
        if sq in occupied_cities or sq == here or not world.is_land(*sq):
            continue
        if terrain.dist(here, sq) > 3 or not any(
                terrain.dist(sq, (c['x'], c['y'])) <= 3 for c in cities):
            continue
        stack = [e for e in enemies if (e['x'], e['y']) == sq]
        defence = max((e.get('defence', 0) * (1.5 if e.get('veteran') else 1)
                       * (2 if e.get('fortified') else 1) for e in stack), default=0)
        if world.terrain(*sq) in {terrain.FOREST, terrain.HILLS, terrain.MOUNTAINS, terrain.RIVER}:
            defence *= 2
        attack = unit.get('attack', 0) * (1.5 if unit.get('veteran') else 1)
        if attack <= 0 or attack < 1.5 * defence:
            continue
        result.append((terrain.dist(here, sq), defence, sq))
    return [sq for _, _, sq in sorted(result)]
