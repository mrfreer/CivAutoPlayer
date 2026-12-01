"""Planning confidence for cached city units; never authorizes an input."""
VERSION = 'fresh_city_roster_v1'
MAX_CACHED_TURNS = 3


class RefreshSchedule:
    """Back off unchanged unresolved visits; never extend identity freshness."""
    VERSION = 'unchanged_roster_retry_backoff_v1'

    def __init__(self):
        self.visits = {}

    def request(self, city, roster, native_turn, urgent=False):
        key = (city['id'], city['x'], city['y'])
        signature = (city.get('name'), tuple(sorted(
            tuple(u.get(k) for k in ('id', 'type', 'home', 'identity_last_seen_native'))
            for u in roster)))
        old = self.visits.get(key)
        changed = old is None or old['signature'] != signature or native_turn < old['turn']
        attempts = 0 if changed else old['attempts']
        interval = 3 if urgent else min(24, 3 * 2**min(max(attempts-1, 0), 3))
        newly_urgent = urgent and old is not None and not old['urgent']
        if not changed and native_turn-old['turn'] < interval and not newly_urgent:
            old['urgent'] = urgent
            return False
        self.visits[key] = dict(signature=signature, turn=native_turn,
                               attempts=attempts+1, interval=interval, urgent=urgent)
        return True


def usable(unit):
    if unit.get('identity_source') != 'cached_city_type':
        return True
    age = unit.get('identity_age_turns')
    return type(age) is int and 0 <= age <= MAX_CACHED_TURNS
