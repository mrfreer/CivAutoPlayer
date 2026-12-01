"""Short-lived proof of an exact selected unit and verified viewport alignment."""
from dataclasses import dataclass
import unit_registry
from unit_selection import movement_value

VERSION='verified_selection_reuse_v1'
VIEWPORT_VERSION='verified_viewport_reuse_v2'
MAX_AGE=10.0


def identity_state(snapshot,me):
    return (getattr(snapshot,'native_turn',None),me,
        tuple(sorted((u['id'],u['type'],u.get('home'),u.get('veteran',False)) for u in snapshot.units(me))),
        tuple(sorted((c['id'],c.get('owner'),c['x'],c['y']) for c in snapshot.cities())))


@dataclass
class Lease:
    state: tuple
    civ: int
    uid: int
    kind: str
    created: float
    alignment: object
    reuse_viewport: bool=False

    @classmethod
    def create(cls,snapshot,me,unit,registry,image,pos,now,reuse_viewport=False):
        if (snapshot.selected_unit_id(me)!=unit['id'] or pos is None
                or getattr(snapshot,'native_turn',None) is None):return None
        offset=registry.aligned_offset(image)
        if offset is None or ((unit['x']-pos[0])%80,unit['y']-pos[1])!=offset:return None
        alignment=unit_registry.UnitRegistry()
        alignment.offset=offset;alignment.scene=registry.scene
        return cls(identity_state(snapshot,me),me,unit['id'],unit['type'],now,alignment,reuse_viewport)

    def verify(self,snapshot,me,info,image,cities,now):
        if now-self.created>MAX_AGE:return None,'expired'
        if snapshot is None or me!=self.civ:return None,'civilization_changed'
        if identity_state(snapshot,me)!=self.state:return None,'turn_or_roster_changed'
        uid=snapshot.selected_unit_id(me)
        if uid is None:return None,'selected_unit_unreadable'
        if not self.reuse_viewport and uid!=self.uid:return None,'selected_unit_changed'
        if not info.valid or (not self.reuse_viewport and info.type!=self.kind) or snapshot.civ_id(info.civ)!=me:
            return None,'panel_conflict'
        if movement_value(info.moves) is None:return None,'unreadable_moves'
        roster=unit_registry.UnitRegistry();roster.refresh(snapshot.units(me))
        units=[u for u in roster.candidates(me,info.type,info,snapshot.cities()) if u['id']==uid]
        if len(units)!=1:return None,'roster_conflict'
        offset=self.alignment.aligned_offset(image)
        if offset is None:return None,'viewport_changed'
        known={(c['x'],c['y']) for c in snapshot.cities()}
        if any(((x+offset[0])%80,y+offset[1]) not in known for x,y in cities):
            return None,'city_anchor_conflict'
        unit=units[0];pos=((unit['x']-offset[0])%80,unit['y']-offset[1])
        if not (0<=pos[0]<15 and 0<=pos[1]<12):return None,'unit_outside_view'
        return pos,'verified'
