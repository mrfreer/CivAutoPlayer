"""Seeded, bounded treaty-breaking experiments for one opt-in personality."""
import random

PROFILE = 'surprise-attack'
CHANCE = .20
RECONSIDER_TURNS = 40
AUTHORIZATION_TURNS = 20


class Policy:
    def __init__(self, seed):
        self.seed = seed
        self.next_roll = {}
        self.authorized = {}
        self.commitments = {}
        self.next_opportunity = 0

    def commit_campaign(self,rival,turn,started):
        """Finish an already-authorized campaign within its original turn budget."""
        end=self.authorized.get(rival,0)
        deadline=self.commitments.get(rival,started+90)  # fixed for this authorization grant
        if turn<end and turn<deadline:
            self.commitments.setdefault(rival,deadline)
            self.authorized[rival]=max(end,deadline)
            return self.authorized[rival]!=end
        return False

    def update(self, me, turn, eligible, peaceful):
        self.authorized = {c: end for c, end in self.authorized.items()
                           if c in peaceful and turn < end}
        if self.authorized:
            return set(self.authorized), []
        if turn < self.next_opportunity:
            return set(), []
        candidates = sorted(c for c in eligible & peaceful if turn >= self.next_roll.get(c, 0))
        if not candidates:
            return set(), []
        # One rival per opportunity; no new roll on repeated planner calls.
        rival = candidates[0]
        self.next_roll[rival] = turn + RECONSIDER_TURNS
        self.next_opportunity = turn + RECONSIDER_TURNS
        roll = random.Random(f'surprise-v1:{self.seed}:{me}:{rival}:{turn}').random()
        accepted = roll < CHANCE
        if accepted:
            self.authorized[rival] = turn + AUTHORIZATION_TURNS
            self.commitments.pop(rival,None)
        return set(self.authorized), [dict(seed=self.seed, rival=rival, turn=turn,
            roll=roll, probability=CHANCE, authorized=accepted,
            authorization_until=self.authorized.get(rival), reconsider_after=self.next_roll[rival])]


def eligible_rivals(snapshot, me, distance):
    """Consider explored cities near our existing offensive units only."""
    attackers = [u for u in snapshot.units(me) if u.get('attack', 0) >= 3
                 and u.get('moves', 0) > 0 and u['type'] not in ('Settlers', 'Diplomat')]
    return {c['owner'] for c in snapshot.cities() if c['owner'] not in (0, me)
            and snapshot.explored(me, c['x'], c['y'])
            and any(distance((u['x'], u['y']), (c['x'], c['y'])) <= 6 for u in attackers)}


def order_context(snapshot, me, unit_id, origin, target, turn, authorized, *, min_attack=3):
    unit = next((u for u in snapshot.units(me) if u['id'] == unit_id), None)
    if (unit is None or unit.get('attack', 0) < min_attack or unit.get('moves', 0) <= 0
            or (unit['x'], unit['y']) != tuple(origin)
            or not snapshot.explored(me, *target)):
        return None
    owners = {c['owner'] for c in snapshot.cities() if (c['x'], c['y']) == tuple(target)}
    owners.update(u['civ'] for u in snapshot.units() if (u['x'], u['y']) == tuple(target))
    rivals = owners - {me}
    if len(rivals) != 1:
        return None
    rival = next(iter(rivals))
    if rival not in authorized or not snapshot.diplomacy(me, rival).get('peace'):
        return None
    return dict(me=me, unit_id=unit_id, origin=tuple(origin), target=tuple(target), rival=rival, turn=turn)


def treaty_menu(frame):
    import menus
    cancel = menus.find_text(frame, 'Cancel action')
    attack = menus.find_text(frame, 'Break treaty')
    if cancel is None or attack is None or attack[0] <= cancel[0]:
        return None
    return 'Treaty', [('Cancel action', *cancel), ('Break treaty', *attack)]
