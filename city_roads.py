"""Conservative early city links, using only terrain the worker already roads."""
import heapq
from itertools import combinations
import terrain as T


def neighbors(square):
    x,y=square
    for dy in (-1,0,1):
        for dx in (-1,0,1):
            if (dx or dy) and 0<=y+dy<T.H:
                yield ((x+dx)%T.W,y+dy)


def roaded(world,square,cities):
    return square in cities or world.has(*square,T.ROAD|T.CITY)


def route(world,start,goal,cities,blocked=(),limit=20):
    """Prefer existing roads and short missing links; never cross unsupported terrain."""
    blocked=set(blocked)
    if start in blocked or goal in blocked:return None
    queue=[(0,0,start)];best={start:(0,0)};parent={}
    while queue:
        cost,steps,square=heapq.heappop(queue)
        if best.get(square)!=(cost,steps):continue
        if square==goal:
            path=[square]
            while square!=start:square=parent[square];path.append(square)
            return list(reversed(path))
        if steps>=limit:continue
        for nxt in neighbors(square):
            if nxt in blocked or not world.is_land(*nxt):continue
            ready=roaded(world,nxt,cities)
            if not ready and world.terrain(*nxt) not in T.ROAD_TRADE:continue
            # Existing road links are cheap, but not free (avoid huge detours).
            score=(cost+(1 if ready else 6),steps+1)
            if score<best.get(nxt,(float('inf'),float('inf'))):
                best[nxt]=score;parent[nxt]=square
                heapq.heappush(queue,(*score,nxt))
    return None


def network(world,cities):
    groups={};component=0
    for start in sorted(cities):
        if start in groups:continue
        component+=1;groups[start]=component;todo=[start]
        while todo:
            for nxt in neighbors(todo.pop()):
                if nxt not in groups and world.is_land(*nxt) and roaded(world,nxt,cities):
                    groups[nxt]=component;todo.append(nxt)
    return groups


def connected_pairs(world,our_cities):
    cities={(c['x'],c['y']) for c in our_cities};groups=network(world,cities)
    pairs=list(combinations(sorted(cities),2))
    return dict(connected_pairs=sum(groups[a]==groups[b] for a,b in pairs),
                total_pairs=len(pairs),components=len({groups[c] for c in cities}))


def plan(world,here,our_cities,blocked=(),taken=(),skip=()):
    """Return one missing road tile on the cheapest nearby unconnected city link."""
    if not 2<=len(our_cities)<=5:return None
    cities={(c['x'],c['y']) for c in our_cities};blocked=set(blocked)
    groups=network(world,cities)
    reachable=T.reachable(world,here,15,blocked)
    candidates=[]
    for a,b in combinations(sorted(cities),2):
        if groups[a]==groups[b]:continue
        if T.dist(a,b)>12:continue
        path=route(world,a,b,cities,blocked)
        if not path:continue
        missing=[p for p in path if not roaded(world,p,cities)]
        if not missing:continue
        possible=[p for p in missing if p in reachable and p not in taken and (p,'road') not in skip]
        if not possible:continue
        # Start near the worker, retaining preference for a nearly complete link.
        square=min(possible,key=lambda p:(T.dist(here,p),path.index(p),p))
        candidates.append(((len(missing),len(path),T.dist(here,square),a,b),square,a,b,len(missing)))
    if not candidates:return None
    _,square,a,b,count=min(candidates)
    return dict(square=square,job='road',cities=[a,b],missing_tiles=count)


def danger_blocks(cities,units,me,radius=2):
    """Keep civilian construction and travel away from rival cities and armed units."""
    centers=[(c['x'],c['y']) for c in cities if c['owner']!=me]
    centers += [(u['x'],u['y']) for u in units if u['civ']!=me and u.get('attack',0)>0]
    return {((x+dx)%T.W,y+dy) for x,y in centers
            for dx in range(-radius,radius+1) for dy in range(-radius,radius+1)
            if 0<=y+dy<T.H}
