"""Shared early expansion policy; personalities diverge after four cities."""

EARLY_CITIES = 4
VERSION = 'early_four_cities_v2'


def enabled(comparison=None):
    """Only this trial's control arm restores the previous ordering."""
    return not (comparison and comparison.get('rule') == 'founding_priority'
                and comparison.get('variant', 'control') == 'control')


def wants_founder(c):
    committed = c.get('founders', c['settlers']) + c.get('settlers_building', 0)
    return (c['n_cities'] < EARLY_CITIES
            and c['n_cities'] + committed < min(EARLY_CITIES, c.get('city_target', 12))
            and c.get('free_sites', 0) > committed
            and c['size'] >= 2 and c['defenders'] >= 1
            and c.get('modern', 1) >= 1
            and not c['disorder'] and not c['threatened']
            and c.get('supported', 0) < c.get('cap', c['size'] + 1))


def review_due(*, cities, units, city, nearby, defenders, cap, free_sites,
               production_name, settlers_building, protected, turn, last_review, founders=None):
    """Revisit idle build choices; never discard invested shields."""
    context = dict(n_cities=len(cities), settlers=sum(u['type']=='Settlers' for u in units),
        settlers_building=settlers_building, free_sites=free_sites,
        size=city['size'], defenders=len(defenders), disorder=city['disorder'],
        threatened=bool(nearby), supported=sum(u.get('home')==city['id'] for u in units), cap=cap)
    if founders is not None:
        context['founders'] = founders
    return (wants_founder(context) and production_name != 'Settlers'
            and city.get('shields', 0) == 0 and not protected
            and turn - last_review >= 10)
