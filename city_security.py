"""Capture retention and quoted, affordable emergency defender purchases."""
import re
import time
import menus
import ocr
import production
import terrain
import winio
from production import DEFENDERS

VERSION='capture_garrison_and_quoted_buy_v1'
HOLD_TURNS=20


def key(city):return city['id'],city['x'],city['y']
def location(obj):return obj['x'],obj['y']
def guards(city,units):
    return [u for u in units if location(u)==location(city) and u['type'] in DEFENDERS]


class Security:
    def __init__(self):
        self.previous=None;self.captures={};self.assignments={};self.attempted={};self.buy_failures={}

    def observe(self,cities,me,turn):
        current={key(c):c['owner'] for c in cities};events=[]
        if self.previous is not None:
            for city in cities:
                k=key(city)
                if city['owner']==me and k in self.previous and self.previous[k]!=me:
                    self.captures[k]=turn
                    events.append(dict(city_id=city['id'],city=city['name'],location=location(city),turn=turn,previous_owner=self.previous[k]))
        self.previous=current
        self.captures={k:t for k,t in self.captures.items() if current.get(k)==me and 0<=turn-t<HOLD_TURNS}
        self.attempted={k:t for k,t in self.attempted.items() if 0<=turn-t<2}
        return events

    def recent(self,city):return key(city) in self.captures

    def buy_failed(self,city,turn):
        count,_=self.buy_failures.get(key(city),(0,0));count+=1
        until=turn+min(20,2**min(count,5))
        self.buy_failures[key(city)]=(count,until)
        return until

    def buy_ready(self,city,turn):return turn>=self.buy_failures.get(key(city),(0,0))[1]

    def allocate(self,cities,units,needs,retain,distance):
        own={key(c):c for c in cities};live={u['id']:u for u in units}
        self.assignments={uid:k for uid,k in self.assignments.items()
                          if uid in live and live[uid]['type'] in DEFENDERS and k in self.captures and k in own}
        donated={}
        for uid in self.assignments:
            source=next((key(c) for c in cities if location(c)==location(live[uid])),None)
            if source:donated[source]=donated.get(source,0)+1
        for k in sorted(self.captures,key=lambda k:self.captures[k],reverse=True):
            target=own[k]
            arriving=sum(dest==k and location(live[uid])!=location(target) for uid,dest in self.assignments.items())
            missing=max(0,needs.get(k,2)-len(guards(target,units))-arriving)
            choices=[]
            for u in units:
                if u['type'] not in DEFENDERS or u['id'] in self.assignments or u.get('busy'):continue
                if location(u)==location(target):continue
                source=next((c for c in cities if location(c)==location(u)),None)
                if source and (self.recent(source) or len(guards(source,units))-donated.get(key(source),0)<=retain[key(source)]):continue
                d=distance(location(u),location(target))
                if d<=10:choices.append((d,-u.get('defence',0),u['id'],source))
            for _,_,uid,source in sorted(choices,key=lambda r:r[:3]):
                if missing<=0:break
                if source and len(guards(source,units))-donated.get(key(source),0)<=retain[key(source)]:continue
                self.assignments[uid]=k
                if source:donated[key(source)]=donated.get(key(source),0)+1
                missing-=1
        return self.assignments


def buy_quote(frame):
    """Read only a closed, named purchase dialog, including its actual currency."""
    title_hit=menus.find_text(frame,'Cost to complete',ink=(235,235,235))
    bounds=menus.dialog_bounds(frame,title_hit[1],title_hit[0]) if title_hit else None
    if bounds is None:return None
    x0,y0,x1,y1=bounds
    rows=menus.rows(frame,x0=x0,x1=x1,y0=y0,y1=y1,ink=(235,235,235))
    title=next((y for y,_,t in rows if t.strip()=='Cost to complete'),None)
    if title is None:return None
    text={y:t.strip() for y,_,t in rows}
    unit=re.fullmatch(r'('+ '|'.join(re.escape(n) for n in DEFENDERS)+r'): [oO$]?(\d+)',text.get(title+8,''))
    treasury=re.fullmatch(r'Treasury: [oO$]?(\d+)',text.get(title+16,''))
    if not unit or not treasury:return None
    # Civ shows only the three quote rows when funds are insufficient.
    # There are deliberately no Yes/No choices in this shorter dialog.
    if int(unit[2])>int(treasury[1]) and y1==title+26:
        return dict(unit=unit[1],cost=int(unit[2]),treasury=int(treasury[1]),items=[])
    items=[]
    for label,y in [('Yes',title+24),('No',title+32)]:
        if not any(ocr.read_line(frame.px,x0,x1,y,ink=ink,learn=False).strip()==label
                   for ink in ((0,0,0),(235,235,235))):return None
        items.append((label,y,x0+6))
    return dict(unit=unit[1],cost=int(unit[2]),treasury=int(treasury[1]),items=items)


def buy_menu(frame):
    quote=buy_quote(frame)
    return ('defender_buy',quote['items']) if quote and quote['items'] else None


class DefenseMixin:
    def security_event(self,kind,**data):
        if getattr(self,'recorder',None):self.recorder.event(kind,turn=len(self.turns_seen),**data)

    def security_update(self,s,me):
        if not hasattr(self,'city_security'):self.city_security=Security()
        security=self.city_security
        for event in security.observe(s.cities(),me,len(self.turns_seen)):
            event.pop('turn',None);self.security_event('capture_security_started',**event)
        own=s.cities(me);units=s.units(me);needs={};retain={}
        for city,near,_ in self.threats(s,me):
            k=key(city);needs[k]=self.city_need(s,me,city,near)
            retain[k]=needs[k] if near or city['name']==self.capital_name(s,me) else 1
        security.allocate(own,units,needs,retain,self.map_dist)
        protected=set(security.assignments)
        for city in own:
            if security.recent(city):protected.update(u['id'] for u in guards(city,units))
        self.security_protected=protected
        offensive=getattr(self,'campaign',None)
        if offensive:
            for uid in protected:
                if uid in offensive.members:
                    offensive.members.pop(uid)
                    self.security_event('capture_guard_retasked',unit_id=uid)
        return security

    def security_actions(self,frame,s,me):
        security=self.security_update(s,me);turn=len(self.turns_seen)
        # Visit a donor's verified roster to wake a parked assigned defender.
        attempts=getattr(self,'security_wakes',set())
        for city in s.cities(me):
            eligible=[u for u in guards(city,s.units(me)) if u['id'] in security.assignments
                      and security.assignments[u['id']]!=key(city)
                      and (u.get('fortified') or u.get('sentry'))
                      and (u['id'],turn) not in attempts]
            if eligible:
                for u in eligible:attempts.add((u['id'],turn))
                self.security_wakes=attempts
                self.security_visit={'city':key(city),'wake':[u['id'] for u in eligible]}
                if self.open_city(frame,city['name']):self.want_change=False;return True
                self.security_visit=None
        candidates=[]
        for city,near,_ in self.threats(s,me):
            count=len(guards(city,s.units(me)))
            need=self.city_need(s,me,city,near)
            if (count<need and (security.recent(city) or (near and count==0))
                    and not city['disorder'] and security.attempted.get(key(city))!=turn
                    and security.buy_ready(city,turn)):
                candidates.append((not security.recent(city),-len(near),city))
        if candidates:
            city=sorted(candidates,key=lambda item:item[:2])[0][2]
            security.attempted[key(city)]=turn
            self.security_visit={'city':key(city),'buy':True}
            if self.open_city(frame,city['name']):self.want_change=False;return True
            self.security_visit=None
        return False

    def security_order(self,s,me,unit,here_city,pos,cities,frame):
        security=getattr(self,'city_security',None)
        if security is None:return None
        uid=unit['id'];target=security.assignments.get(uid)
        if target:
            city=next((c for c in s.cities(me) if key(c)==target),None)
            if city:
                self.scout_ids.discard(uid);self.reinforce.pop(uid,None)
                if location(unit)==location(city):return ['f']
                self.security_event('capture_reinforcement_order',unit_id=uid,city=city['name'])
                return self.march_keys(location(unit),location(city),pos,cities,frame)
        if here_city and security.recent(here_city) and unit['type'] in DEFENDERS:
            self.scout_ids.discard(uid);self.reinforce.pop(uid,None)
            return ['f']
        return None

    def handle_security_visit(self,frame):
        visit=getattr(self,'security_visit',None)
        if not visit:return False
        # Optional transactions never fall through into generic Enter handling.
        self.security_visit=None
        if not frame.is_city_screen():return False
        s=self.snap(max_age=0);me=self.my_civ(s) if s else None
        city=self.match_roster_city(frame.city_roster_title(),s.cities(me)) if me is not None else None
        if city is None or key(city)!=visit['city']:
            self.security_event('capture_security_visit_unverified');self.press('esc');return True
        if visit.get('wake'):
            self.state.confirm_city_units(*location(city));s=self.snap(max_age=0)
            roster=sorted((u for u in s.units(me) if location(u)==location(city)),key=lambda u:u['id'])
            for index,u in enumerate(roster[:8]):
                if u['id'] not in visit['wake']:continue
                winio.click(self.hwnd,108+16*index,124);time.sleep(.2)
                after=self.snap(max_age=0)
                found=next((v for v in after.units(me) if v['id']==u['id'] and v['type']==u['type']),None) if after else None
                self.security_event('capture_guard_activated',unit_id=u['id'],verified=bool(found and not found.get('fortified') and not found.get('sentry')))
                break
            self.press('esc');return True
        self.buy_security_defender(frame,city,me)
        return True

    def buy_security_defender(self,frame,city,me):
        """Spend only against the native quote and verify the resulting debit."""
        options=None;best=None
        try:
            while True:
                winio.click(self.hwnd,247,110);time.sleep(.3)
                f=self.grab();menu=production.read_menu(f)
                if not menu or menu[0].upper()!=city['name'].upper():
                    self.security_buy_failure('defender_buy_unreadable_menu',city,f);return
                available=[n for n in DEFENDERS if n in [r[0] for r in menu[1]]]
                if options is None:options=list(available);best=options[0] if options else None
                choice=next((n for n in options if n in available),None)
                if choice is None:
                    # All quotes were too expensive; retain the strongest build.
                    if best:self.select_item(f,menu[1],best)
                    return
                options.remove(choice)
                if not self.select_item(f,menu[1],choice):return
                time.sleep(.2);f=self.grab();before=self.snap(max_age=0)
                current=next((c for c in before.cities(me) if key(c)==key(city)),None) if before else None
                if not f.is_city_screen() or current is None:return
                code=current['production']
                if not 0<=code<28 or before.unit_type(code)['name']!=choice:return
                winio.click(self.hwnd,302,110);time.sleep(.3)
                f=self.grab();quote=buy_quote(f)
                if quote is None:
                    self.security_buy_failure('defender_buy_quote_unreadable',city,f);self.press('esc');return
                fresh=self.snap(max_age=0)
                if (fresh is None or quote['unit']!=choice or quote['treasury']!=fresh.gold(me)):
                    self.security_buy_failure('defender_buy_quote_mismatch',city,f);self.press('esc');return
                if getattr(self,'city_security',None):self.city_security.buy_failures.pop(key(city),None)
                self.security_event('defender_buy_quote',city=city['name'],**{k:v for k,v in quote.items() if k!='items'})
                if quote['cost']==0:
                    self.press('esc');return
                if quote['cost']>quote['treasury']:
                    self.press('esc');time.sleep(.2);continue
                if not self.select_item(f,quote['items'],'Yes',reader=buy_menu):return
                time.sleep(.3);after=self.snap(max_age=0)
                result=next((c for c in after.cities(me) if key(c)==key(city)),None) if after else None
                verified=bool(result and after.gold(me)==quote['treasury']-quote['cost']
                              and result['shields']>current['shields'])
                self.security_event('defender_production_purchased',city=city['name'],unit=choice,
                                    cost=quote['cost'],verified=verified,
                                    interpretation='funded_production_not_confirmed_deployed_unit')
                return
        finally:
            self.want_change=False
            self.press('esc')

    def security_buy_failure(self,kind,city,frame):
        if not hasattr(self,'city_security'):self.city_security=Security()
        until=self.city_security.buy_failed(city,len(self.turns_seen))
        self.security_event(kind,city=city['name'],retry_after=until)
        capture=getattr(self,'snapshot',None)
        if capture:capture(kind,frame=frame)
