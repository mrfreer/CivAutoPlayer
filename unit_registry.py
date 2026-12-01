"""Fresh unit roster and visually verified viewport alignment.

IDs are scoped to a civilization. Missing units are removed, never resurrected
from history; a remembered screen offset is usable only in the same map view.
"""
from collections import defaultdict
from unit_selection import movement_value


class UnitRegistry:
    def __init__(self):
        self.units = {}
        self.tiles = {}
        self.offset = None
        self.scene = None

    def refresh(self, units):
        self.units = {(u['civ'],u['id']):dict(u) for u in units}
        tiles=defaultdict(list)
        for key,u in self.units.items():tiles[u['x'],u['y']].append(key)
        self.tiles=dict(tiles)

    def candidates(self, me, kind, panel=None, cities=()):
        moves=movement_value(getattr(panel,'moves',None))
        if moves is not None:moves=float(moves)
        # Only exact readable home names are evidence. An unreadable home row
        # must not eliminate otherwise viable units.
        homes={c['id'] for c in cities if panel is not None and 'id' in c and c.get('name') in panel.lines[3:]}
        units=[];self.candidate_audit=[]
        for (c,_),u in self.units.items():
            if c!=me:continue
            reasons=[]
            if u['type']!=kind:reasons.append('type_mismatch')
            if u['moves']<=0:reasons.append('no_moves')
            for flag in ('busy','fortified','sentry'):
                if u.get(flag):reasons.append(flag)
            if moves is not None and abs(u['moves']-moves)>=.02:reasons.append('moves_mismatch')
            if homes and u.get('home') not in homes:reasons.append('home_mismatch')
            self.candidate_audit.append(dict(id=u['id'],rejections=reasons))
            if not reasons:units.append(u)
        return units

    @staticmethod
    def signature(image):
        if image is None:return None
        # Native game coordinates. Keep textured land tiles; uniform ocean or
        # black unexplored space cannot prove the viewport stayed stationary.
        image=image.convert('RGB').resize((320,200),0)
        result={}
        for y in range(12):
            for x in range(15):
                pixels=tuple(image.crop((80+x*16,8+y*16,96+x*16,24+y*16)).getdata())
                if len(set(pixels))>=8:result[x,y]=pixels
        return result

    def remember(self, offset, image):
        self.offset=offset;self.scene=self.signature(image)

    def aligned_offset(self, image):
        current=self.signature(image)
        if not self.scene or not current:return None
        common=set(self.scene)&set(current)
        if len(common)<12:return None
        equal=sum(sum(a==b for a,b in zip(self.scene[k],current[k]))>=244 for k in common)
        return self.offset if equal/len(common)>=.9 else None
