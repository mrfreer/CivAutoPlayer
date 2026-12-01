"""Locate a city only when visible city anchors establish a unique translation."""
import ocr


def centered_label(frame, name):
    """Verify Find City's centered target even when a unit covers its sprite.

    Own city labels are cyan, directly below the tile. Require an exact
    complete name and a text midpoint inside the center tile; clipped,
    neighboring and unreadable labels cannot establish the target.
    """
    ink=(12,227,235)
    text=ocr.read_line(frame.px,160,240,120,ink=ink,learn=False).strip()
    if not name or '?' in text or text.casefold()!=name.casefold():return None
    columns=[x for x in range(160,240) if any(frame.px[x,y]==ink for y in range(120,128))]
    if not columns or columns[0]==160 or columns[-1]==239:return None
    midpoint=(columns[0]+columns[-1])/2
    return (7,6) if 192<=midpoint<208 else None


def locate(screen_cities, cities, target, cols=15, rows=12):
    screen=set(screen_cities)
    if len(screen)<2:return None
    world={(c['x'],c['y']) for c in cities}
    offsets={((x-sx)%80,y-sy) for x,y in world for sx,sy in screen}
    valid=[(dx,dy) for dx,dy in offsets
           if 0<=(target['x']-dx)%80<cols and 0<=target['y']-dy<rows
           and all(((sx+dx)%80,sy+dy) in world for sx,sy in screen)]
    if len(valid)!=1:return None
    dx,dy=valid[0];square=((target['x']-dx)%80,target['y']-dy)
    # A unit drawn over the requested city can hide its city sprite.
    return square if 0<=square[0]<cols and 0<=square[1]<rows else None
