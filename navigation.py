"""Shortest land routes on Civ's east-west wrapping map."""
from collections import deque


def next_step(world, start, goal, blocked=(), width=80, height=50, blocked_edges=(), max_steps=None):
    """Return a direction, or None when the destination cannot be reached."""
    start = (start[0] % width, start[1])
    goal = (goal[0] % width, goal[1])
    blocked = set(blocked)
    blocked_edges = set(blocked_edges)
    if start == goal or goal in blocked or not world.is_land(*goal):
        return None
    seen = {start}
    queue = deque([(start, None, 0)])
    while queue:
        (x, y), first, steps = queue.popleft()
        if max_steps is not None and steps >= max_steps:
            continue
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dx == dy == 0:
                    continue
                square = ((x + dx) % width, y + dy)
                if (square in seen or square in blocked or ((x, y), square) in blocked_edges or
                        not 0 <= square[1] < height or not world.is_land(*square)):
                    continue
                step = first or (dx, dy)
                if square == goal:
                    return step
                seen.add(square)
                queue.append((square, step, steps + 1))
    return None


def road_step(world,start,goal,blocked=(),width=80,height=50,blocked_edges=(),max_steps=16):
    """Prefer connected known roads while retaining a bounded land route.

    Costs are a road preference, not a complete Civ combat/movement simulator.
    """
    if not hasattr(world,'has'):return next_step(world,start,goal,blocked,width,height,blocked_edges,max_steps)
    import heapq
    start=(start[0]%width,start[1]);goal=(goal[0]%width,goal[1])
    blocked=set(blocked);edges=set(blocked_edges)
    if start==goal or goal in blocked or not world.is_land(*goal):return None
    limit=16 if max_steps is None else max_steps
    queue=[(0,0,start,None)];best={(start,0):0}
    while queue:
        cost,steps,here,first=heapq.heappop(queue)
        if best.get((here,steps))!=cost:continue
        if here==goal:return first
        if steps>=limit:continue
        for dy in (-1,0,1):
            for dx in (-1,0,1):
                if not (dx or dy):continue
                nxt=((here[0]+dx)%width,here[1]+dy)
                if nxt in blocked or (here,nxt) in edges or not 0<=nxt[1]<height or not world.is_land(*nxt):continue
                value=cost+(1 if world.has(*here,9) and world.has(*nxt,9) else 3)
                key=(nxt,steps+1)
                if value<best.get(key,float('inf')):
                    best[key]=value;heapq.heappush(queue,(value,steps+1,nxt,first or (dx,dy)))
    return None
