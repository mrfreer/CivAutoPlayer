"""Pure selection checks, also used by offline identity replay."""
from fractions import Fraction
import re
import numpy as np


def movement_value(text):
    """Decode whole moves/thirds, including captured OCR notation ``0.2``.

    Game memory stores movement in thirds. Other decimal OCR readings stay
    unknown instead of eliminating otherwise plausible roster candidates.
    """
    if not isinstance(text,str):return None
    match=re.fullmatch(r'(\d+)\.([012])',text)
    if match:return Fraction(int(match[1])*3+int(match[2]),3)
    if not re.fullmatch(r'\d+(?:/\d+)?',text):return None
    try:
        value=Fraction(text)
        return value if value.denominator in (1,3) else None
    except (ValueError,ZeroDivisionError):return None


def panel_signature(info):
    # The eighth OCR row intersects stacked-unit icons. It is not unit text.
    return tuple(info.lines[:7])


def exhausted(info):
    value=movement_value(info.moves)
    return value is not None and value<=0


def marker(images):
    """Return marker and evidence; equal animation scores are ambiguous."""
    arrays=[np.asarray(i)[8:200,80:320] for i in images]
    diff=np.zeros((192,240),dtype=np.int32)
    for a in arrays[1:]:
        diff += np.any(a != arrays[0],axis=2)
    scores=diff.reshape(12,16,15,16).sum(axis=(1,3))
    ranked=sorted(((int(scores[y,x]),x,y) for y in range(12) for x in range(15)),reverse=True)
    high,x,y=ranked[0]
    reason='marker_missing' if high<200 else 'marker_ambiguous' if ranked[1][0]==high else 'marker_found'
    return ((x,y) if reason=='marker_found' else None),dict(reason=reason,
        frame_count=len(images),tile_scores=scores.tolist(),top_score=high,runner_up=ranked[1][0])


def memory_signature(snapshot, me):
    """Compare decoded own rosters and city anchors around the screen burst."""
    units=snapshot.units(me)
    cities=snapshot.cities()
    return (getattr(snapshot,'year',None),
            tuple(sorted(tuple(sorted(u.items())) for u in units)),
            tuple(sorted(tuple(sorted(c.items())) for c in cities)),
            snapshot.selection_signature() if hasattr(snapshot,'selection_signature') else None)


def view_stable(images):
    """Reject map pans/fades; allow local blinking, water and unit animation."""
    first=np.asarray(images[0])[8:200,80:320]
    for image in images[1:]:
        changed=np.any(np.asarray(image)[8:200,80:320]!=first,axis=2)
        tiles=changed.reshape(12,16,15,16).sum(axis=(1,3))
        if np.count_nonzero(tiles>64)>18:
            return False
    return True


def anchored_selected_position(snapshot,me,info,screen_cities):
    """Replace a missing blink only with a stable selector and unique map fit.

    Called after the burst's roster/selector/panel and viewport checks pass.
    Two or more visible city anchors must all agree on exactly one offset.
    """
    if len(screen_cities)<2 or not hasattr(snapshot,'selected_unit_id'):return None
    uid=snapshot.selected_unit_id(me)
    if uid is None:return None
    import unit_registry
    roster=unit_registry.UnitRegistry();roster.refresh(dict(u,civ=me) for u in snapshot.units(me))
    candidates=[u for u in roster.candidates(me,info.type,info,snapshot.cities()) if u['id']==uid]
    if len(candidates)!=1:return None
    known={(c['x'],c['y']) for c in snapshot.cities()}
    sx,sy=next(iter(screen_cities))
    offsets={((x-sx)%80,y-sy) for x,y in known}
    matches=[(ox,oy) for ox,oy in offsets if all(((x+ox)%80,y+oy) in known for x,y in screen_cities)]
    if len(matches)!=1:return None
    ox,oy=matches[0];u=candidates[0];pos=((u['x']-ox)%80,u['y']-oy)
    return pos if 0<=pos[0]<15 and 0<=pos[1]<12 else None


def terrain_selected_position(unit,grid,known,width=80,height=50):
    """Locate a selected unit by a unique visible coastline/knowledge pattern.

    Only observed L/W cells and the explored/unknown boundary are compared.
    Uniform terrain, small views and near-ties remain unresolved.
    """
    rows=len(grid);cols=len(grid[0]) if rows else 0
    ranked=[]
    for py in range(rows):
        for px in range(cols):
            ox=(unit['x']-px)%width;oy=unit['y']-py
            wrong=land=water=compared=0
            for y,row in enumerate(grid):
                for x,kind in enumerate(row):
                    wy=y+oy
                    if not 0<=wy<height:continue
                    expected=known.get(((x+ox)%width,wy),'.')
                    if kind in ('L','W'):
                        compared+=1;land+=kind=='L';water+=kind=='W'
                    wrong+=kind!=expected
            if compared>=40 and min(land,water)>=4:
                ranked.append((wrong,ox,oy,px,py,compared))
    ranked.sort()
    if not ranked:return None
    best=ranked[0]
    if best[0]>max(2,int(best[5]*.07)):return None
    if len(ranked)>1 and ranked[1][0]-best[0]<4:return None
    return dict(position=(best[3],best[4]),offset=(best[1],best[2]),
                compared=best[5],mismatches=best[0],runner_up=ranked[1][0] if len(ranked)>1 else None)
