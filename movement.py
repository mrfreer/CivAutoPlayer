"""Remember rejected directed moves without permanently banning a tile."""


class NoProgress:
    """Bound unchanged visits per real unit, independent of selection order."""
    def __init__(self, limit=4):
        self.limit=limit
        self.entries={}

    @staticmethod
    def identity(unit):
        return unit['civ'],unit['id'],unit['type']

    @staticmethod
    def state(unit,turn):
        return (turn,unit['x'],unit['y'],unit['moves'],
                bool(unit.get('busy')),bool(unit.get('fortified')),bool(unit.get('sentry')))

    def observe(self,unit,turn):
        self.entries={k:v for k,v in self.entries.items() if turn-v['state'][0]<2}
        key=self.identity(unit);state=self.state(unit,turn)
        entry=self.entries.get(key)
        if entry is None or entry['state']!=state:
            entry=dict(state=state,visits=0,attempted=set());self.entries[key]=entry
        entry['visits']+=1
        return entry['visits']>=self.limit

    def attempt(self,unit,key):
        attempted=self.entries[self.identity(unit)]['attempted']
        if key in attempted:return False
        attempted.add(key)
        return True

    def attempted(self,unit,key):
        return key in self.entries[self.identity(unit)]['attempted']

    def visits(self,unit):
        return self.entries[self.identity(unit)]['visits']


class RejectedMoves:
    def __init__(self):
        self.failures = {}
        self.history = {}

    def reject(self, unit, origin, direction, turn):
        target = ((origin[0] + direction[0]) % 80, origin[1] + direction[1])
        key = (unit, origin, target)
        self.history = {k: v for k, v in self.history.items() if 0 <= turn-v[0] < 128}
        count = self.history.get(key, (turn, 0))[1] + 1
        self.history[key] = (turn, count)
        self.failures[key] = turn + min(64, 8 * 2**min(count-1, 3))

    def succeeded(self, unit, origin, direction):
        target = ((origin[0] + direction[0]) % 80, origin[1] + direction[1])
        key = (unit, origin, target)
        self.failures.pop(key, None)
        self.history.pop(key, None)

    def edges(self, unit, turn):
        self.failures = {k: expiry for k, expiry in self.failures.items() if turn < expiry}
        return {(a, b) for (uid, a, b) in self.failures if uid == unit}

    def blocked(self, unit, origin, direction, turn):
        target = ((origin[0] + direction[0]) % 80, origin[1] + direction[1])
        return (origin, target) in self.edges(unit, turn)
