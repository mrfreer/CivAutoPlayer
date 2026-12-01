"""Observed-map sea exploration and conservative early transport routing.

Rules: original Civilization manual, Naval Transport and unit descriptions.
https://oldgamesdownload.com/manual/sid-meier-s-civilization-dos-mac-windows-manual-english/
Triremes deliberately stay coastal on every step, even with a Lighthouse.
"""
from collections import deque
from exploration import DIRS

SHIPS={'Trireme':dict(capacity=2,moves=3,coastal=True,tech='Map Making'),
       'Sail':dict(capacity=3,moves=3,coastal=False,tech='Navigation'),
       'Frigate':dict(capacity=4,moves=3,coastal=False,tech='Magnetism'),
       'Transport':dict(capacity=8,moves=4,coastal=False,tech='Industrialization')}
PREFERENCE=('Transport','Frigate','Sail','Trireme')


def neighbors(square):
    x,y=square
    return [(((x+dx)%80,y+dy),(dx,dy)) for dx,dy in DIRS if 0<=y+dy<50]


def coastal(square,known):return any(known.get(n)=='L' for n,_ in neighbors(square))


def reachable_water(start,kind,known):
    seen={start};q=deque([start]);water=set()
    while q:
        sq=q.popleft()
        for n,_ in neighbors(sq):
            if n in seen or known.get(n)!='W':continue
            if SHIPS[kind]['coastal'] and not coastal(n,known):continue
            seen.add(n);water.add(n);q.append(n)
    return water


def sea_order(start,kind,known,blocked=(),edges=(),landing=None,visits=None):
    """Route only over revealed water, allowing a ship to leave a friendly port.

    Unknown water ahead becomes eligible after the ship reveals it. Early hulls
    never choose an offshore step; later transports can cross observed ocean.
    """
    if kind not in SHIPS:return None
    blocked=set(blocked);edges=set(edges);seen={start};q=deque([(start,None,0)])
    candidates=[];visits=visits or {}
    while q:
        sq,first,d=q.popleft()
        if first is not None:
            gain=sum(n not in known for n,_ in neighbors(sq))
            landing_match=landing is not None and any(n==landing for n,_ in neighbors(sq))
            if landing_match or gain:
                candidates.append(((1000 if landing_match else gain)/(1+d)/(1+visits.get(sq,0)),
                                   -d,sq,first))
        for n,step in neighbors(sq):
            if n in seen or n in blocked or (sq,n) in edges or known.get(n)!='W':continue
            if SHIPS[kind]['coastal'] and not coastal(n,known):continue
            seen.add(n);q.append((n,first or step,d+1))
    if not candidates:return None
    best=max(candidates)
    return dict(direction=best[-1],target=best[-2],reason='landing_approach' if landing else 'sea_frontier')
