"""Spot tribal villages ("huts") on the map screen.

Civ doesn't store huts in its map data (it works them out from the map
seed), so the bot looks for the hut picture instead: the yellow roof and
brown walls from Civ's sprite sheet SP257.PIC, at their exact place inside
a 16x16 map square. Entering a hut gives gold, a technology, free units or
a new city - well worth a detour for the explorer.
"""
ROOF, WALL = (252, 252, 148), (140, 88, 40)
PRIORITY_VERSION='nearby_tribal_villages_v1'
PRIORITY_VARIANT='nearby_tribal_villages'
AGGRESSIVE_VARIANT='aggressive_tribal_villages'


def military_explorer(unit, units, cities):
    """Eligible land explorers; never recruit a civilian or a city's only guard."""
    from exploration_director import SCOUTS
    if not unit or unit['type'] not in SCOUTS:return False
    here=(unit['x'],unit['y'])
    if any((c['x'],c['y'])==here for c in cities):
        return any(u['id']!=unit['id'] and (u['x'],u['y'])==here
                   and u['type'] in SCOUTS for u in units)
    return True

# (dx, dy, 0=roof / 1=wall) inside the square, taken from SP257.PIC.
PATTERN = [(4, 9, 0), (5, 8, 0), (5, 9, 0), (5, 11, 1), (5, 12, 1), (6, 7, 0),
           (6, 8, 0), (6, 10, 1), (6, 11, 1), (6, 12, 1), (7, 6, 0), (7, 7, 0),
           (7, 8, 0), (7, 9, 1), (7, 10, 1), (7, 11, 1), (7, 12, 1), (8, 5, 0),
           (8, 6, 0), (8, 7, 0), (8, 9, 1), (9, 5, 0), (9, 6, 0), (9, 7, 0),
           (9, 9, 1), (10, 6, 0), (10, 7, 0), (10, 8, 0), (10, 9, 1),
           (10, 10, 1), (10, 11, 1), (10, 12, 1), (11, 7, 0), (11, 8, 0),
           (11, 10, 1), (11, 11, 1), (11, 12, 1), (12, 8, 0), (12, 9, 0),
           (12, 11, 1), (12, 12, 1), (13, 9, 0)]


def _close(a, b, tol=24):
    return all(abs(p - q) <= tol for p, q in zip(a, b))


def find(px, map_x, map_y, tile, cols, rows):
    """Screen squares (col, row) that show a hut."""
    found = set()
    for r in range(rows):
        for c in range(cols):
            x0, y0 = map_x + tile * c, map_y + tile * r
            # The live map draws this sprite one pixel up/left relative to
            # its SP257.PIC atlas cell. Retain atlas alignment for replay.
            hits = max(sum(_close(px[x0 + dx + ox, y0 + dy + oy], ROOF if k == 0 else WALL)
                           for dx, dy, k in PATTERN) for ox,oy in ((0,0),(-1,-1)))
            if hits >= len(PATTERN) * 0.85:
                found.add((c, r))
    return found


def state(snapshot,me):
    """Compact own-empire evidence; changes are not assumed to be hut rewards."""
    units=snapshot.units(me)
    return dict(gold=snapshot.gold(me),techs=sorted(snapshot.techs(me)),
        units={u['id']:dict(type=u['type'],position=(u['x'],u['y'])) for u in units},
        cities={(c['x'],c['y']) for c in snapshot.cities(me)})


class Tracker:
    def __init__(self):
        self.known={};self.visited=set();self.positions={};self.orders={}
        self.pending=[];self.monitors={};self.events=[];self.sequence=0

    def emit(self,kind,elapsed,**data):
        self.events.append(dict(kind=kind,turn=elapsed+1,elapsed_turns=elapsed,**data))

    def sightings(self,positions,elapsed):
        for sq in positions:
            if sq in self.visited:continue
            if sq not in self.known:self.emit('tribal_hut_seen',elapsed,location=sq)
            self.known[sq]=elapsed

    def order(self,uid,origin,destination,visible,snapshot,me,elapsed):
        if destination not in self.known:return
        before=state(snapshot,me)
        self.orders[uid]=dict(origin=origin,target=destination,elapsed=elapsed,
            visible=destination in visible,before=before)
        self.emit('tribal_hut_entry_order',elapsed,unit_id=uid,origin=origin,target=destination,
                  hut_visible_at_order=destination in visible,verification='input_planned_not_entry_confirmed')

    def observe(self,snapshot,me,elapsed,settled=False):
        now=state(snapshot,me);units=now['units']
        arrivals={}
        for uid,u in units.items():
            sq=u['position'];previous=self.positions.get(uid)
            order=self.orders.get(uid)
            moved=previous is not None and previous['position']!=sq
            ordered=order and order['target']==sq and order['origin']!=sq and elapsed-order['elapsed']<=2
            if sq in self.known and (moved or ordered):arrivals.setdefault(sq,(uid,order))
        for uid,order in self.orders.items():
            sq=order['target']
            if sq in self.known and sq in now['cities']-order['before']['cities']:
                arrivals.setdefault(sq,(uid,order))
        for sq,(uid,order) in arrivals.items():
            self.sequence+=1;visit=f'hut-{self.sequence}'
            recent=bool(order and order['target']==sq and elapsed-order['elapsed']<=2)
            confirmed=bool(recent and order['visible'])
            item=dict(visit_id=visit,unit_id=uid,location=sq,elapsed=elapsed,
                confirmed_contact=confirmed,before=order['before'] if recent else None,notices=[])
            self.pending.append(item);self.visited.add(sq);self.known.pop(sq,None)
            self.monitors[uid]=dict(visit_id=visit,since=elapsed,missing=None)
            self.emit('tribal_hut_visit',elapsed,visit_id=visit,unit_id=uid,location=sq,
                confirmed_contact=confirmed,evidence='memory_arrival_after_visible_hut_order' if confirmed else 'arrival_at_cached_hut_location')
        if settled:
            for item in self.pending:
                before=item['before'];changes={}
                if before:
                    changes=dict(gold_delta=now['gold']-before['gold'],
                        new_technologies=sorted(set(now['techs'])-set(before['techs'])),
                        new_units=[dict(unit_id=uid,type=u['type']) for uid,u in units.items()
                                   if uid not in before['units'] or before['units'][uid]['type']!=u['type']],
                        new_cities=sorted(now['cities']-before['cities']))
                self.emit('tribal_hut_outcome',elapsed,visit_id=item['visit_id'],unit_id=item['unit_id'],
                    location=item['location'],confirmed_contact=item['confirmed_contact'],notices=item['notices'],
                    changes=changes,attribution='associated_changes_not_isolated_causation')
            self.pending=[]
        for uid,monitor in list(self.monitors.items()):
            if elapsed-monitor['since']>5:self.monitors.pop(uid);continue
            if uid in units:monitor['missing']=None
            elif monitor['missing'] is None:monitor['missing']=elapsed
            elif elapsed>monitor['missing']:
                self.emit('tribal_hut_unit_missing',elapsed,visit_id=monitor['visit_id'],unit_id=uid,
                          attribution='repeated_decoded_absence_after_visit_not_proven_combat')
                self.monitors.pop(uid)
        self.positions=units
        self.orders={uid:o for uid,o in self.orders.items() if elapsed-o['elapsed']<=2 and o['target'] not in self.visited}

    def notice(self,text,elapsed):
        if not self.pending:return
        item=self.pending[-1]
        if elapsed-item['elapsed']>2:return
        lower=text.lower();kind=None
        if 'barbar' in lower:kind='barbarians_notice'
        elif 'mercenar' in lower:kind='mercenaries_notice'
        elif 'ancient' in lower and ('scroll' in lower or 'wisdom' in lower):kind='technology_notice'
        elif ('tribe' in lower or 'village' in lower) and ('gold' in lower or 'treasure' in lower):kind='gold_notice'
        elif ('tribe' in lower or 'village' in lower) and ('join' in lower or 'civiliz' in lower):kind='friendly_tribe_notice'
        if kind and kind not in item['notices']:
            item['notices'].append(kind);item['confirmed_contact']=True
            self.emit('tribal_hut_notice',elapsed,visit_id=item['visit_id'],outcome=kind,text=text[:1000])
