"""Active strategy identities; retired implementation is retained for historical evidence."""
NAMES = {'standard': 'Standard Bot', 'army-aggressive': 'Army Aggressive Bot',
         'builder': 'Builder Bot', 'balanced': 'Balanced Bot', 'science': 'Science Bot',
         'surprise-attack': 'Surprise Attack Bot'}

# NAMES remains the historical catalog for old results and policy regressions.
DEFAULT_PROFILE = 'standard'
ACTIVE_NAMES = {DEFAULT_PROFILE: 'Civ Bot'}


def army_profile(profile):
    return profile in ('army-aggressive', 'surprise-attack', 'berzerker')


def campaign_ready(cities, gold):
    return (len(cities) >= 3 and sum(c['size'] for c in cities) >= 9
            and gold >= 30 and not any(c.get('disorder') for c in cities))


def campaign_allowed(profile, cities, gold):
    """Economy-focused personalities raid once established; army starts early."""
    return profile == 'standard' or army_profile(profile) or campaign_ready(cities, gold)


def aggressive_guard(profile,city,capital,retained,nearby_attack_strength):
    """A raid leaves a guard; a quiet interior city may retain its Militia."""
    if (not army_profile(profile) or city.get('name')==capital
            or city.get('disorder') or nearby_attack_strength>=6):return None
    modern=[u for u in retained if u['type'] in ('Phalanx','Musketeers','Riflemen','Mech. Inf.')]
    if not modern and nearby_attack_strength==0:
        modern=[u for u in retained if u['type']=='Militia']
    if not modern:return None
    return max(modern,key=lambda u:u.get('defence',0)*(1.5 if u.get('veteran') else 1))['id']


def campaign_hostile(profile,me,diplomacy,surprise_targets=()):
    """Peace stays protected except explicitly authorized surprise rivals."""
    return {c for c in range(8) if c!=me and (profile=='berzerker' or c==0 or
        (profile=='surprise-attack' and c in surprise_targets) or
        (not diplomacy(me,c).get('peace') and
         (army_profile(profile) or diplomacy(me,c).get('war'))))}


def campaign_exclusions(profile,scouts,protected):
    """An aggressive army can reassign explorers; home guards stay protected."""
    return set(protected)|set(scouts)


def production_context(profile, context):
    result = dict(context)
    result['bot_profile'] = profile
    if profile in ('builder','science','balanced'):
        if not result.get('campaign_economy_ready', False):
            result['campaign_role'] = None
        result['builder_priority'] = not bool(result.get('campaign_role'))
    return result
