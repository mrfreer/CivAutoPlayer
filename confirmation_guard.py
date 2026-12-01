"""Bound Enter confirmations across handlers, ignoring decorative animation."""
from collections import defaultdict
import hashlib
import json
import re
import diplomacy
import menus
import production
import ocr

VERSION='semantic_enter_guard_v2'


class Guard:
    def __init__(self,limit=2):
        self.limit=limit;self.progress=None;self.attempts=defaultdict(int)

    def allow(self,context,progress=None):
        # A missing memory read never establishes progress or clears history.
        if progress is not None:
            if self.progress is not None and progress!=self.progress:self.attempts.clear()
            self.progress=progress
        key=json.dumps(context,sort_keys=True)
        if self.attempts[key]>=self.limit:return False
        self.attempts[key]+=1
        return True

    def confirmed(self,context):
        """A verified departure ends this particular dialog interaction."""
        self.attempts.pop(json.dumps(context,sort_keys=True),None)

    def unsent(self,context):
        key=json.dumps(context,sort_keys=True)
        self.attempts[key]=max(0,self.attempts[key]-1)


def memory_progress(snapshot,me):
    """Own game changes, excluding UI-only unit-type hiding in city rosters."""
    if snapshot is None or me is None:return None
    units=snapshot.field('units')[me*128*12:(me+1)*128*12]
    # Ignore type byte 3 (Civ temporarily replaces it with FF in cities),
    # selection bit 04, stack links and other UI bookkeeping.
    troops=[(r[0]&0xEB,r[1],r[2],r[4],r[11])
            for i in range(0,len(units),12) if len(r:=units[i:i+12])==12]
    cities=[tuple(c.get(k) for k in ('id','x','y','size','owner','production','food','shields','buildings','disorder'))
            for c in snapshot.cities(me)]
    progress=(snapshot.year,snapshot.gold(me),snapshot.tax_rate(me),snapshot.science_rate(me),
              snapshot.government(me),snapshot.field('advances')[me*10:(me+1)*10].hex(),cities,troops)
    return hashlib.sha256(json.dumps(progress).encode()).hexdigest()


def context(frame):
    """Only recognised text/menus or bounded dialog text can distinguish UI.

    Unknown text and graphics share one conservative context. Map water,
    portraits, blinking cursors, highlight colours and source handlers do not
    create new retry budgets.
    """
    city_name=menus.city_name_dialog(frame)
    if city_name is not None:return ['city_name',city_name['name']]
    emissary=diplomacy.emissary_signature(frame)
    if emissary is not None:return ['emissary',emissary.hex()]
    if frame.is_diplomacy():return ['diplomacy',diplomacy.signature(frame).hex()]
    # Find City is a white text-entry overlay, not one of the gray list
    # dialogs. Its background still contains the map's end-turn prompt.
    # Require both its exact title and closed border before using the input.
    px=frame.px
    if (all(px[x,y]==(0,0,0) for y in (78,102) for x in range(64,289))
        and all(px[x,y]==(0,0,0) for x in (64,288) for y in range(78,103))):
        title=ocr.read_line(px,65,288,80,learn=False).strip()
        if title=='Where in the heck is ... (city name)':
            name=ocr.read_line(px,66,202,91,learn=False).replace('?','').strip()
            return ['find_city',name]
    # Actual checkbox changes are verified option-dialog changes. Omitting
    # them would mistake five legitimate startup toggles for an Enter loop.
    options=[]
    for y in range(20,110):
        label=ocr.read_line(frame.px,34,128,y,learn=False).lstrip('?')
        if label in ('AutoSave','Animations','Enemy Moves','Civilopedia Text','Palace'):
            checked=sum(frame.px[x,yy]==(0,0,0) for yy in range(y,y+8) for x in range(28,35))>6
            options.append([label,checked])
    if len(options)>=3:return ['game_options',options]
    for name,reader in [('government',menus.read_government_menu),('science',menus.read_science_menu),('production',production.read_menu)]:
        result=reader(frame)
        if result:return [name,result[0],[row[0] for row in result[1]]]
    prompt=frame.continue_prompt()
    if prompt:return ['information',prompt]
    title=frame.city_roster_title()
    if title:return ['city_roster',title]
    boxes=set()
    for x,y in ((40,40),(60,60),(90,85),(110,77),(160,85),(160,120),(220,150)):
        bounds=menus.dialog_bounds(frame,x,y)
        if bounds:boxes.add(bounds)
    if boxes:
        x0,y0,x1,y1=max(boxes,key=lambda b:(b[2]-b[0])*(b[3]-b[1]))
        for ink in ((235,235,235),(0,0,0)):
            text=' '.join(' '.join(t.split()) for _,_,t in menus.rows(frame,x0=x0,x1=x1,y0=y0,y1=y1,ink=ink))
            if len(re.findall(r'[A-Za-z]{3,}',text))>=2 and text.count('?')<=len(text)*.05:
                return ['dialog_text',text]
        return ['unclassified']  # A visible overlay hides background map prompts.
    if frame.is_map_view() and not frame.has_popup():
        if frame.end_of_turn():return ['end_turn']
        panel=frame.panel_lines()[:7]
        return ['unit_panel',panel] if panel and all('?' not in t for t in panel) else ['unclassified']
    return ['unclassified']
