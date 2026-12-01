"""Recurring land/frontier audit, scout activation and transport missions."""
from collections import Counter
import time
import exploration
import naval_exploration as sea
import production
import terrain
import winio

VERSION='coordinated_land_exploration_v2'
SCOUTS={'Militia','Cavalry','Chariot','Knights','Legion','Phalanx','Musketeers','Riflemen','Mech. Inf.'}
LOC=lambda u:(u['x'],u['y'])


class Director:
    def __init__(self):
        self.known={};self.report=None;self.signature=None;self.last_event=None
        self.visit_attempts=set();self.missions={};self.visits=Counter()

    def review(self,s,me,world,turn,blocked):
        self.world=world
        # Recompute after discoveries within a turn as well as at turn changes.
        visibility=s.field('visibility') if hasattr(s,'field') else None
        signature=(turn,visibility,tuple((c['id'],LOC(c),c['owner']) for c in s.cities()))
        if signature==self.signature:return self.report
        self.signature=signature
        self.known={(x,y):'L' if world.is_land(x,y) else 'W'
                    for y in range(50) for x in range(80) if s.explored(me,x,y)}
        own=s.cities(me);units=s.units(me)
        starts=[LOC(c) for c in own]+[LOC(u) for u in units if u['type'] in SCOUTS]
        land=exploration.frontier_review(self.known,starts,blocked)
        water_frontiers={sq for sq,k in self.known.items() if k=='W' and any(n not in self.known for n,_ in sea.neighbors(sq))}
        self.report=dict(turn=turn,state=land['state'],land_frontiers=len(land['frontiers']),
                         reachable_land_frontiers=len(land['reachable_frontiers']),
                         known_tiles=len(self.known),sea_frontiers=len(water_frontiers),
                         coastal_cities=sum(bool(c.get('coastal')) for c in own))
        self.visit_attempts={k for k in self.visit_attempts if k[-1]==turn}
        live={u['id']:u for u in units}
        self.missions={uid:m for uid,m in self.missions.items() if uid in live and live[uid]['type'] in sea.SHIPS}
        return self.report


class ExplorationMixin:
    def first_scout_enabled(self):
        return getattr(self,'early_first_scout',
                       getattr(self,'experiment_variant','control')=='early_first_scout')

    def scout_garrison_need(self,s,me,city,near,unit_id=None):
        """The first early land scout may leave one guard in a quiet small city."""
        usual=self.city_need(s,me,city,near)
        report=getattr(getattr(self,'exploration_director',None),'report',None) or {}
        recent=getattr(self,'city_security',None)
        if (self.first_scout_enabled()
                and report.get('land_frontiers',0)>0
                and not (getattr(self,'scout_ids',set())-{unit_id})
                and len(s.cities(me))<3 and city.get('size',99)<3
                and not near and not city.get('disorder')
                and not (recent and recent.recent(city))):
            return 1
        return usual

    def exploration_event(self,kind,**data):
        if getattr(self,'recorder',None):self.recorder.event(kind,turn=len(self.turns_seen),**data)

    def review_exploration(self,s,me):
        if not hasattr(s,'explored') or getattr(self,'state',None) is None:return None
        world=terrain.read_map(self.state)
        if world is None:return None
        director=getattr(self,'exploration_director',None)
        if director is None:self.exploration_director=director=Director()
        report=director.review(s,me,world,len(self.turns_seen),self.route_blocks(s,me))
        if not hasattr(self,'exploration_map'):self.exploration_map=exploration.Map()
        self.exploration_map.known=dict(director.known)
        if director.last_event!=report:
            self.exploration_event('exploration_review',**{k:v for k,v in report.items() if k!='turn'})
            director.last_event=dict(report)
        return director

    def explorer_context(self,s,me,city,names):
        d=self.review_exploration(s,me)
        if d is None:return {}
        ships=[u for u in s.units(me) if u['type'] in sea.SHIPS]
        best=next((n for n in sea.PREFERENCE if n in names),None)
        component=sea.reachable_water(LOC(city),best,d.known) if best else set()
        need_sea=any(n not in d.known for sq in component for n,_ in sea.neighbors(sq))
        def covers(kind,loc):
            if best is None or (not sea.SHIPS[best]['coastal'] and sea.SHIPS[kind]['coastal']):return False
            return loc in component or any(n in component for n,_ in sea.neighbors(loc))
        covering=any(covers(u['type'],LOC(u)) for u in ships)
        building=any(0<=c['production']<28 and s.unit_type(c['production'])['name'] in sea.SHIPS
                     and covers(s.unit_type(c['production'])['name'],LOC(c)) for c in s.cities(me))
        near=next((near for c,near,_ in self.threats(s,me) if c['id']==city['id']),[])
        return dict(exploration_audited=True,land_exploration_state=d.report['state'],
                    first_scout_priority=(self.first_scout_enabled()
                        and not self.scout_ids and d.report['land_frontiers']>0),
                    scout_garrison_target=self.scout_garrison_need(s,me,city,near),
                    need_ship=need_sea and not covering and not building,
                    exploration_ship=best,
                    explorer_production_committed=any(c['id']!=city['id'] and 0<=c['production']<28
                        and s.unit_type(c['production'])['name'] in ('Militia','Cavalry','Chariot')
                        for c in s.cities(me)))

    def exploration_actions(self,frame,s,me):
        d=self.review_exploration(s,me)
        if d is None:return False
        units=s.units(me);turn=len(self.turns_seen)
        for hull in units:
            if hull['type'] in sea.SHIPS:
                d.missions.setdefault(hull['id'],dict(started=turn,passenger=None,landing=None))
        self.scout_ids.intersection_update(u['id'] for u in units if u['type'] in SCOUTS)
        by_id={u['id']:u for u in units};ports={LOC(c) for c in s.cities(me)}
        passengers={m['passenger'] for m in d.missions.values() if m['passenger'] is not None}
        for uid in list(self.scout_ids):
            u=by_id[uid]
            if (u.get('busy') or ((u.get('fortified') or u.get('sentry'))
                    and LOC(u) not in ports and uid not in passengers)):
                self.scout_ids.discard(uid)
                self.exploration_event('explorer_replacement_needed',unit_id=uid,reason='inactive_field_unit')
        desired=2 if d.report['land_frontiers'] else (1 if d.report['sea_frontiers'] else 0)
        offensive=getattr(self,'campaign',None)
        reserved=(set(getattr(self,'security_protected',()))|set(getattr(offensive,'members',{}))
                  |set(getattr(self,'campaign_protected',())))
        # Recruit spare units every turn, including those already fortified.
        for city,near,_ in self.threats(s,me):
            roster=sorted((u for u in units if LOC(u)==LOC(city)),key=lambda u:u['id'])
            guards=[u for u in roster if u['type'] in production.DEFENDERS and u['id'] not in self.scout_ids]
            for u in sorted(roster,key=lambda u:(u['type']!='Militia',u.get('defence',0),u['id'])):
                if len(self.scout_ids)>=desired:break
                if u['id'] in self.scout_ids or u['id'] in reserved or u['type'] not in SCOUTS or u.get('busy'):continue
                keep=self.scout_garrison_need(s,me,city,near,unit_id=u['id'])
                if u['type'] in production.DEFENDERS and len(guards)-1<keep:continue
                self.scout_ids.add(u['id'])
                if u in guards:guards.remove(u)
                self.exploration_event('explorer_assigned',unit_id=u['id'],city=city['name'])
            for hull in roster:
                if hull['type'] not in sea.SHIPS:continue
                m=d.missions[hull['id']]
                if m['passenger'] is None:
                    scout=next((u for u in roster if u['id'] in self.scout_ids and u['id'] not in passengers),None)
                    if scout:m['passenger']=scout['id'];passengers.add(scout['id'])
            wanted=[u['id'] for u in roster[:8] if u['id'] in self.scout_ids
                    and (u.get('fortified') or u.get('sentry'))
                    and not (u.get('sentry') and any(m.get('boarding_verified') and m['passenger']==u['id'] for m in d.missions.values()))]
            # Wake idle ships too; they must not stay in the generic sentry path.
            wanted += [u['id'] for u in roster[:8] if u['type'] in sea.SHIPS
                       and (u.get('fortified') or u.get('sentry'))]
            token=(city['id'],turn)
            if wanted and token not in d.visit_attempts:
                d.visit_attempts.add(token);self.exploration_visit=dict(city_id=city['id'],unit_ids=wanted)
                if self.open_city(frame,city['name']):self.want_change=False;return True
                self.exploration_visit=None
        return False

    def handle_exploration_visit(self,frame):
        visit=getattr(self,'exploration_visit',None)
        if not visit:return False
        self.exploration_visit=None
        if not frame.is_city_screen():return False
        s=self.snap(max_age=0);me=self.my_civ(s) if s else None
        city=self.match_roster_city(frame.city_roster_title(),s.cities(me)) if me is not None else None
        if city is None or city['id']!=visit['city_id']:self.press('esc');return True
        self.state.confirm_city_units(*LOC(city));s=self.snap(max_age=0)
        roster=sorted((u for u in s.units(me) if LOC(u)==LOC(city)),key=lambda u:u['id'])
        for index,u in enumerate(roster[:8]):
            if u['id'] not in visit['unit_ids']:continue
            winio.click(self.hwnd,108+16*index,124);time.sleep(.2)
            fresh=self.snap(max_age=0)
            found=next((v for v in fresh.units(me) if v['id']==u['id'] and v['type']==u['type']),None) if fresh else None
            self.exploration_event('explorer_activated',unit_id=u['id'],unit_type=u['type'],
                verified=bool(found and not found.get('fortified') and not found.get('sentry')))
            break
        self.press('esc');return True

    def naval_order(self,s,me,unit):
        d=self.review_exploration(s,me)
        if d is None:return ['space']
        uid=unit['id'];here=LOC(unit);units=s.units(me)
        mission=d.missions.setdefault(uid,dict(started=len(self.turns_seen),passenger=None,landing=None))
        passenger=next((u for u in units if u['id']==mission['passenger'] and u['type'] in SCOUTS),None)
        if passenger is None and mission['passenger'] is not None:
            self.exploration_event('naval_passenger_missing',ship_id=uid,unit_id=mission['passenger'])
            mission.update(passenger=None,landing=None,boarding_verified=False)
        city=next((c for c in s.cities(me) if LOC(c)==here),None)
        if passenger is None and city:
            available=[u for u in units if u['id'] in self.scout_ids and LOC(u)==here and u['type'] in SCOUTS]
            if not available:
                claimed={m['passenger'] for sid,m in d.missions.items() if sid!=uid}
                available=sorted((u for u in units if u['id'] in self.scout_ids and u['type'] in SCOUTS
                                  and u['id'] not in claimed),key=lambda u:self.map_dist(LOC(u),here))
            if available:passenger=available[0];mission['passenger']=passenger['id']
        if passenger and LOC(passenger)==here and city and passenger.get('moves',0)<=0:
            # Wait until the shore scout can walk onto the offshore ship.
            return ['space']
        if passenger and city and LOC(passenger)!=here and len(self.turns_seen)-mission['started']<20:
            return ['space']
        if city:
            carried=[u for u in units if LOC(u)==here and u['type'] not in sea.SHIPS and u.get('sentry')]
            guards=[u for u in units if LOC(u)==here and u['type'] in production.DEFENDERS and not u.get('sentry')]
            near=next((n for c,n,_ in self.threats(s,me) if c['id']==city['id']),[])
            if carried and (len(guards)<self.city_need(s,me,city,near)
                            or any(u['id']!=mission['passenger'] for u in carried)
                            or len(carried)>sea.SHIPS[unit['type']]['capacity']):return ['space']
            if passenger is None and len(self.turns_seen)-mission['started']<3:return ['space']
        if passenger and not city and LOC(passenger)!=here and self.map_dist(LOC(passenger),here)==1:
            return ['space']  # hold the offshore boarding square for the scout
        if passenger and LOC(passenger)==here and self.exploration_director.known.get(here)=='W':
            if not mission.get('boarding_verified'):
                mission['boarding_verified']=True
                self.exploration_event('naval_boarding_observed',ship_id=uid,unit_id=passenger['id'],location=here)
            blocked=self.route_blocks(s,me)
            rejected=getattr(self,'rejected_moves',None)
            landing_edges=rejected.edges(passenger['id'],len(self.turns_seen)) if rejected else ()
            landings=[sq for sq,k in d.known.items() if k=='L' and sq not in blocked
                      and (here,sq) not in landing_edges
                      and sq not in {LOC(c) for c in s.cities()} and any(n not in d.known for n,_ in sea.neighbors(sq))]
            mission['landing']=min(landings,key=lambda sq:self.map_dist(here,sq),default=None)
            if mission['landing'] and self.map_dist(here,mission['landing'])==1:
                if passenger.get('moves',0)<=0:return ['space']
                token=(len(self.turns_seen),here)
                if mission.get('unload_attempt')!=token:
                    mission['unload_attempt']=token
                    self.exploration_event('naval_unload_requested',ship_id=uid,unit_id=passenger['id'],target=mission['landing'])
                    return ['u']
                return ['space']
        guard=getattr(self,'rejected_moves',None)
        edges=guard.edges(uid,len(self.turns_seen)) if guard else ()
        d.visits[uid,here]+=1
        choice=sea.sea_order(here,unit['type'],d.known,self.route_blocks(s,me),edges,
                            mission['landing'],{sq:n for (who,sq),n in d.visits.items() if who==uid})
        if choice:
            self.exploration_event('naval_exploration_order',ship_id=uid,ship_type=unit['type'],
                origin=here,target=choice['target'],direction=choice['direction'],passenger=mission['passenger'],
                coastal_only=sea.SHIPS[unit['type']]['coastal'])
            return [self.DIRECTION_KEYS[choice['direction']]]
        self.exploration_event('naval_frontier_blocked',ship_id=uid)
        return ['space']

    def explorer_transport_order(self,s,me,unit,pos,cities,frame):
        d=getattr(self,'exploration_director',None)
        if d is None or unit['id'] not in self.scout_ids:return None
        for ship_id,m in d.missions.items():
            ship=next((u for u in s.units(me) if u['id']==ship_id and u['type'] in sea.SHIPS),None)
            if ship is None:continue
            if m['passenger'] is None and LOC(ship)==LOC(unit):m['passenger']=unit['id']
            if m['passenger']!=unit['id']:continue
            if m.get('landing') and LOC(unit)==m['landing'] and d.known.get(LOC(unit))=='L':
                self.exploration_event('naval_landing_observed',unit_id=unit['id'],ship_id=ship_id,location=LOC(unit))
                m.update(passenger=None,landing=None,boarding_verified=False)
                return None
            source=next((c for c in s.cities(me) if LOC(c)==LOC(unit)),None)
            if source:
                near=next((n for c,n,_ in self.threats(s,me) if c['id']==source['id']),[])
                remaining=sum(u['id']!=unit['id'] and LOC(u)==LOC(source) and u['type'] in production.DEFENDERS for u in s.units(me))
                if remaining<self.city_need(s,me,source,near):
                    m['passenger']=None;self.scout_ids.discard(unit['id']);return None
            if d.known.get(LOC(unit))=='W' and LOC(unit)==LOC(ship):
                landing=m.get('landing')
                if landing and self.map_dist(LOC(unit),landing)==1:
                    dx=(landing[0]-unit['x']+40)%80-40;dy=landing[1]-unit['y']
                    guard=getattr(self,'rejected_moves',None)
                    if guard and guard.blocked(unit['id'],LOC(unit),(dx,dy),len(self.turns_seen)):return ['space']
                    return [self.DIRECTION_KEYS[(dx,dy)]]
                return ['s']
            if LOC(unit)==LOC(ship):
                token=len(self.turns_seen)
                if m.get('shore_wait_turn')!=token:
                    m['shore_wait_turn']=token;return ['w']
                return ['space']
            if (d.known.get(LOC(unit))=='L' and d.known.get(LOC(ship))=='W'
                    and self.map_dist(LOC(unit),LOC(ship))==1):
                dx=(ship['x']-unit['x']+40)%80-40;dy=ship['y']-unit['y']
                guard=getattr(self,'rejected_moves',None)
                if guard and guard.blocked(unit['id'],LOC(unit),(dx,dy),len(self.turns_seen)):return ['space']
                self.exploration_event('naval_boarding_requested',unit_id=unit['id'],ship_id=ship_id,target=LOC(ship))
                return [self.DIRECTION_KEYS[(dx,dy)]]
            port=next((c for c in s.cities(me) if LOC(c)==LOC(ship)),None)
            if port:return self.march_keys(LOC(unit),LOC(port),pos,cities,frame)
        return None
