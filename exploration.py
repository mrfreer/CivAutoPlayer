"""Explore the accumulated visible map, prioritizing genuinely unknown tiles."""
from collections import Counter, deque
import heapq

VERSION='coordinated_frontier_routes_v2'

DIRS=tuple((x,y) for y in (-1,0,1) for x in (-1,0,1) if x or y)


def frontier_review(known,starts,blocked=(),width=80,height=50):
    """Prove land exhaustion from observed geography, never from route failure."""
    def reachable(obstacles):
        seen={s for s in starts if known.get(s)=='L'};q=deque(seen)
        while q:
            x,y=q.popleft()
            for dx,dy in DIRS:
                n=((x+dx)%width,y+dy)
                if 0<=n[1]<height and n not in seen and n not in obstacles and known.get(n)=='L':
                    seen.add(n);q.append(n)
        return seen
    connected=reachable(set());available=reachable(set(blocked))
    frontiers={sq for sq in connected if any(0<=sq[1]+dy<height
               and ((sq[0]+dx)%width,sq[1]+dy) not in known for dx,dy in DIRS)}
    return dict(state='unknown' if not connected else 'complete' if not frontiers else
                'pending' if frontiers&available else 'blocked',
                connected=connected,frontiers=frontiers,reachable_frontiers=frontiers&available)


class Map:
    def __init__(self,width=80,height=50):
        self.width,self.height=width,height
        self.known={}
        self.visits=Counter()
        self.viewed_frontiers={}
        self.surveyed={}
        self.trails={}
        self.last_choice={}
        self.assignments={}
        self.orders={}
        self.route_failures={}
        self.target_cooldowns={}

    def rejected(self, unit, origin, direction, turn):
        """Count only the exact exploration step proposed this turn."""
        order=self.orders.pop(unit,None)
        if order is None or order[:3] != (self.square(*origin),direction,turn):
            return None
        target=order[3]
        self.route_failures={sq:ts for sq,ts in self.route_failures.items()
                             if ts and 0<=turn-ts[-1]<20}
        failures=[t for t in self.route_failures.get(target,[]) if 0<=turn-t<20]
        failures.append(turn)
        self.route_failures[target]=failures
        until=None
        if len(failures)>=3:
            until=turn+20
            self.target_cooldowns[target]=until
            self.assignments={uid:item for uid,item in self.assignments.items() if item[0]!=target}
        return dict(target=target,failures=len(failures),cooldown_until=until)

    def square(self,x,y):
        return x%self.width,y

    def observe(self,grid,offset):
        for y,row in enumerate(grid):
            for x,kind in enumerate(row):
                sq=self.square(x+offset[0],y+offset[1])
                if 0<=sq[1]<self.height and kind in ('L','W'):
                    self.known[sq]=kind

    def neighbors(self,sq):
        for dx,dy in DIRS:
            n=self.square(sq[0]+dx,sq[1]+dy)
            if 0<=n[1]<self.height:
                yield n,(dx,dy)

    def choose(self,start,unit,blocked=(),edges=(),villages=(),turn=0,cost=None,team=None,prefer_villages=False,village_cost_limit=18):
        start=self.square(*start);self.known[start]='L'
        trail=self.trails.setdefault(unit,deque(maxlen=8))
        if not trail or trail[-1]!=start:
            self.visits[unit,start]+=1;trail.append(start)
        fog_cache={}
        def fog(sq):
            if sq not in fog_cache:
                fog_cache[sq]=frozenset(n for n,_ in self.neighbors(sq) if n not in self.known)
            return fog_cache[sq]
        self.viewed_frontiers[unit,start]=fog(start)
        self.surveyed[start]=fog(start)
        blocked=set(blocked);edges=set(edges);villages=set(villages)
        self.orders={uid:item for uid,item in self.orders.items() if item[2]==turn}
        self.orders.pop(unit,None)
        self.target_cooldowns={sq:t for sq,t in self.target_cooldowns.items() if turn<t}
        self.assignments={uid:item for uid,item in self.assignments.items() if 0<=turn-item[1]<3}
        previous=self.assignments.get(unit,(None,None))[0]
        others=[target for uid,(target,_) in self.assignments.items() if uid!=unit]
        reserved=set().union(*(fog(target) for target in others)) if others else set()
        # Cost-aware routes use only observed passable land and rejected edges.
        queue=[(0,0,start,None)];routes={start:(0,0,None)}
        while queue:
            value,distance,sq,first=heapq.heappop(queue)
            if routes.get(sq)!=(value,distance,first):continue
            for n,d in self.neighbors(sq):
                if n in blocked or (sq,n) in edges or self.known.get(n)!='L':continue
                price=max(1,cost(sq,n)) if cost is not None else 3
                candidate=(value+price,distance+1,first or d)
                if n not in routes or candidate[:2]<routes[n][:2]:
                    routes[n]=candidate;heapq.heappush(queue,(*candidate[:2],n,candidate[2]))
        candidates=[];huts=[];team=team or {}
        for sq,(value,distance,first) in routes.items():
            if first is None:continue
            unknown=fog(sq)
            productive=unknown and unknown!=self.surveyed.get(sq) and unknown!=self.viewed_frontiers.get((unit,sq))
            if (prefer_villages and sq in villages and sq not in self.target_cooldowns
                    and sq not in others and (village_cost_limit is None or value<=village_cost_limit)):
                closer=False
                for uid,position in team.items():
                    if uid==unit or position not in routes or uid in self.assignments:continue
                    dx=abs(sq[0]-position[0])%self.width
                    if max(min(dx,self.width-dx),abs(sq[1]-position[1]))+1<distance:
                        closer=True;break
                if not closer:huts.append((-value+(min(3,value*.25) if sq==previous else 0),sq,first))
            if productive and sq not in self.target_cooldowns:
                independent=len(unknown-reserved)
                # Small lookahead distinguishes a broad frontier from a tiny
                # remaining pocket; it is not a claim of extra sight range.
                area=set(unknown)
                for n,_ in self.neighbors(sq):
                    if n in routes:area.update(fog(n))
                nearby=sum(max(min(abs(sq[0]-target[0]),self.width-abs(sq[0]-target[0])),abs(sq[1]-target[1]))<=3 for target in others)
                gain=independent+.1*len(unknown)+.2*len(area-reserved)
                repeat=self.visits[unit,sq]
                score=gain/(1+value/3)/(1+repeat)/(1+4*nearby)
                # Avoid stealing a frontier much closer to an available teammate.
                for uid,position in team.items():
                    if uid==unit or position not in routes:continue
                    dx=abs(sq[0]-position[0])%self.width
                    other_distance=max(min(dx,self.width-dx),abs(sq[1]-position[1]))
                    if other_distance+2<distance:score*=.65;break
                if len(trail)>1:
                    nxt=self.square(start[0]+first[0],start[1]+first[1])
                    if nxt==trail[-2]:score*=.7
                if sq==previous:score*=1.35  # change goals only for a worthwhile improvement
                candidates.append((score,-value,-repeat,sq,first,len(unknown),value))
            elif not prefer_villages and sq in villages and sq not in self.target_cooldowns:
                huts.append((-value,sq,first))
        if prefer_villages and huts:
            best=max(huts);target,direction=best[1],best[2]
            self.assignments[unit]=(target,turn);self.orders[unit]=(start,direction,turn,target)
            value=routes[target][0]
            self.last_choice[unit]=dict(target=target,expected_reveal=len(fog(target)),route_cost=value,
                committed=target==previous,goal_changed=previous is not None and target!=previous,
                village_priority=True)
            return dict(direction=direction,target=target,reason='nearby_tribal_village')
        if candidates:
            best=max(candidates);target,direction=best[3],best[4]
            self.assignments[unit]=(target,turn)
            self.orders[unit]=(start,direction,turn,target)
            self.last_choice[unit]=dict(target=target,expected_reveal=best[5],route_cost=best[6],
                committed=target==previous,goal_changed=previous is not None and target!=previous)
            return dict(direction=direction,target=target,reason='unexplored_frontier')
        self.assignments.pop(unit,None);self.last_choice.pop(unit,None)
        if huts:
            best=max(huts);self.orders[unit]=(start,best[-1],turn,best[-2])
            return dict(direction=best[-1],target=best[-2],reason='village_after_exploration')
        return None
