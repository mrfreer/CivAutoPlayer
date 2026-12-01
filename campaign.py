"""One bounded land campaign, assembled from surplus units, at existing war."""
import navigation
import production
import terrain
import unit_roster

ATTACKERS=set(production.ATTACKERS)
DEFENDERS=set(production.DEFENDERS)
VERSION='campaign_roster_followthrough_v21'
SIEGE={'Catapult','Cannon','Artillery'}
ARRIVAL_LEADERS = {'Cavalry', 'Chariot', 'Knights', 'Armor'}
MAX_ATTACKERS=4


def location(obj):
    return obj['x'],obj['y']


def field_threats(nearby,cities,me):
    """Parked city defenders screen the assault, not an imminent field army."""
    foreign={location(c) for c in cities if c['owner']!=me}
    return [u for u in nearby if not (location(u) in foreign
            and (u.get('fortified') or u.get('sentry')))]


def strength(units,defending=False):
    return sum(u.get('defence' if defending else 'attack',0)
               *(1.5 if u.get('veteran') else 1)
               *(1.5 if defending and u.get('fortified') else 1) for u in units)


class KnownLand:
    def __init__(self,world,known):
        self.world,self.known=world,known
    def is_land(self,x,y):
        return (x,y) in self.known and self.world.is_land(x,y)
    def has(self,x,y,flag):
        return (x,y) in self.known and hasattr(self.world,'has') and self.world.has(x,y,flag)


class Campaign:
    def __init__(self):
        self.phase='idle';self.target=None;self.base=None;self.members={}
        self.started=0;self.launched=None;self.cooldown={};self.events=[];self.losses=[]
        self.approach=None
        self.launch_margin=1.5
        self.retreat_margin=1.0
        self.mobilize_siege=False
        self.minimum_attackers=2
        self.minimum_escorts=1
        self.rally=None
        self.pending_missing={}
        self.uncertain=False
        self.escort_coordination=False
        self.attack_on_arrival = False

    def emit(self,kind,turn,**details):
        self.events.append(dict(kind=kind,turn=turn,**details))

    def reachable_recruits(self,base,units,needs,excluded):
        available=[]
        for u in units:
            if u['id'] in excluded or u.get('busy'):continue
            distance=terrain.dist(location(u),location(base))
            if distance>8:continue
            home=next((c for c in self.ours if location(c)==location(u)),None)
            if home:
                left=sum(v['id']!=u['id'] and v['type'] in DEFENDERS
                         and location(v)==location(home) for v in units)
                if left<needs.get(home['id'],2):continue
            if distance and navigation.next_step(self.land,location(u),location(base),self.blocks(),max_steps=12) is None:continue
            available.append((distance,u))
        return available

    def recruitment_cost(self,base,units,needs,excluded):
        """Prefer an army's assembly point over the nearest exposed frontier."""
        available = self.reachable_recruits(base, units, needs, excluded)
        attackers=sorted((d for d,u in available if u['type'] in ATTACKERS))
        escorts=sorted((d for d,u in available if u['type'] in DEFENDERS))
        return sum(attackers[:2])+sum(escorts[:1])+12*(max(0,2-len(attackers))+int(not escorts))

    def enemy_strength(self,city,enemies,world):
        defenders=[u for u in enemies if location(u)==location(city) and u.get('defence',0)>0]
        value=max(2,strength(defenders,True))*2  # conservative city screening, not combat odds
        if world.terrain(*location(city)) in {terrain.HILLS,terrain.MOUNTAINS,terrain.RIVER}:
            value*=2
        return value

    def withdraw(self,turn,reason,**details):
        self.phase='retreat'
        if self.target:self.cooldown[self.target['id'],*location(self.target)]=turn+20
        self.emit('campaign_withdrawal',turn,reason=reason,losses=list(self.losses),**details)

    def update(self,cities,units,enemies,war,world,known,needs,turn,excluded=(),rejected_edges=None):
        self.assembly_rejected_edges = rejected_edges or {}
        self.escort_coordination=war.get('escort_coordination',False)
        self.attack_on_arrival = war.get('attack_on_arrival', False)
        units = [u for u in units if unit_roster.usable(u)]
        self.launch_margin=war.get('launch_margin',1.5)
        self.retreat_margin=war.get('retreat_margin',1.0)
        self.mobilize_siege=war.get('mobilize_siege',False)
        self.minimum_attackers=war.get('minimum_attackers',2)
        self.minimum_escorts=war.get('minimum_escorts',1)
        self.cities,self.units,self.enemies=cities,units,enemies
        self.needs,self.world,self.turn=needs,world,turn
        self.ours=[c for c in cities if c['owner']==war['me']]
        self.hostile=set(war['hostile'])
        known_land={sq for sq,kind in known.items() if kind=='L'}|{location(c) for c in self.ours}
        self.land=KnownLand(world,known_land)
        live={u['id']:u for u in units}
        self.uncertain=False
        for uid,record in list(self.members.items()):
            if uid not in live or live[uid]['type']!=record['type']:
                if uid not in live:
                    first=self.pending_missing.setdefault(uid,turn)
                    if turn<=first:
                        self.uncertain=True
                        if not record.get('missing_reported'):
                            record['missing_reported']=True
                            self.emit('campaign_unit_unconfirmed',turn,unit_id=uid,unit_type=record['type'],
                                      attribution='single_snapshot_absence_not_confirmed_loss')
                        continue
                self.losses.append(uid);self.members.pop(uid)
                self.pending_missing.pop(uid,None)
                self.emit('campaign_unit_missing',turn,unit_id=uid,attribution='decoded_disappearance_not_proven_combat')
            else:
                if uid in self.pending_missing:self.emit('campaign_unit_reobserved',turn,unit_id=uid)
                self.pending_missing.pop(uid,None);record.pop('missing_reported',None)
        if not self.ours:
            self.phase='idle';self.members={};return
        if self.uncertain:return
        if self.phase!='idle':
            if self.phase == 'assembly' and not any(c['id'] == self.base['id'] for c in self.ours):
                self.withdraw(turn, 'staging_city_lost')
            current=next((c for c in cities if c['id']==self.target['id'] and location(c)==location(self.target)),None)
            if current and current['owner']==war['me']:
                if self.phase!='hold':
                    self.phase='hold'
                    self.emit('campaign_capture_observed',turn,target=location(current),
                              elapsed_turns=turn-self.started,losses=list(self.losses))
                self.target=current
            elif self.phase=='hold':
                self.withdraw(turn,'captured_city_lost')
            elif self.phase!='retreat' and (current is None or current['owner'] not in self.hostile):
                self.withdraw(turn,'target_missing' if current is None else 'target_now_peaceful')
            elif current:self.target=current
            if self.phase=='assembly' and turn-self.started>=50:self.withdraw(turn,'assembly_budget_exceeded')
            if self.phase=='march' and turn-self.launched>=40:self.withdraw(turn,'campaign_turn_budget_exceeded')
        if self.phase=='retreat':
            home={location(c) for c in self.ours}
            if all(location(live[uid]) in home for uid in self.members):
                self.emit('campaign_ended',turn,losses=list(self.losses))
                self.phase='idle';self.members={}
            else:return
        if self.phase=='hold':
            defenders=sum(u['type'] in DEFENDERS and location(u)==location(self.target) for u in units)
            if defenders >= max(2,needs.get(self.target['id'],2)):
                self.emit('campaign_city_secured',turn,target=location(self.target),
                          elapsed_turns=turn-self.started,losses=list(self.losses))
                self.phase='idle';self.members={}
            return
        if self.phase=='idle':
            candidates=[]
            rejected={}
            def reject(reason):rejected[reason]=rejected.get(reason,0)+1
            potential=sum(sorted((strength([u]) for u in units if u['type'] in ATTACKERS
                                  and u['id'] not in excluded and not u.get('busy')),reverse=True)[:MAX_ATTACKERS])
            target_limit=max(8,potential/self.launch_margin)
            for city in cities:
                sq=location(city);key=(city['id'],*sq)
                if city['owner']==war['me']:continue
                if city['owner'] not in self.hostile:reject('peace_or_not_hostile');continue
                if sq not in known_land:reject('unknown_land');continue
                if self.cooldown.get(key,0)>turn:reject('target_cooldown');continue
                garrison=[u for u in enemies if location(u)==sq and u.get('defence',0)>0]
                if not garrison:reject('unverified_target_garrison');continue
                power=self.enemy_strength(city,enemies,world)
                if power>target_limit:reject('target_strength');continue
                for base in self.ours:
                    # A staging point must already have its home guard. An
                    # empty frontier city is not a usable assembly location.
                    guards=sum(u['type'] in DEFENDERS and location(u)==location(base) for u in units)
                    if guards<needs.get(base['id'],2):reject('home_guard_shortage');continue
                    distance=terrain.dist(location(base),sq)
                    if distance>10:reject('target_distance');continue
                    blocked={location(c) for c in cities if c['owner']!=war['me']}|{location(u) for u in enemies}
                    if navigation.next_step(self.land,location(base),sq,blocked-{sq},max_steps=12) is None:reject('no_known_land_route');continue
                    if self.attack_on_arrival:
                        reason = self.arrival_target_blocker(city, base, units, needs, set(excluded), power)
                        if reason:
                            reject(reason)
                            continue
                    mobilization=self.recruitment_cost(base,units,needs,set(excluded))
                    candidates.append((power+distance+mobilization,city['id'],base['id'],city,base))
            if not candidates:
                signature=(turn,tuple(sorted(rejected.items())))
                if signature!=getattr(self,'last_rejections',None):
                    self.last_rejections=signature
                    self.emit('campaign_candidates_rejected',turn,reasons=rejected)
                return
            _,_,_,self.target,self.base=min(candidates,key=lambda x:x[:3])
            self.phase='assembly';self.started=turn;self.losses=[];self.members={}
            self.pending_missing={}
            self.rally=None
            self.approach=None
            self.assembly_progress=None
            self.emit('campaign_planned',turn,target=location(self.target),owner=self.target['owner'],
                      staging=location(self.base),screened_defence=self.enemy_strength(self.target,enemies,world))
        if self.phase=='assembly':
            # Keep the first-capture objective when a weaker reachable city
            # becomes available while this force is still gathering.
            current_power=self.enemy_strength(self.target,enemies,world)
            alternatives=[]
            for city in cities:
                sq=location(city)
                if (city['id']==self.target['id'] or city['owner'] not in self.hostile
                        or sq not in known_land or self.cooldown.get((city['id'],*sq),0)>turn):continue
                garrison=[u for u in enemies if location(u)==sq and u.get('defence',0)>0]
                if not garrison or city.get('size',99)<=len(garrison):continue
                power=self.enemy_strength(city,enemies,world)
                distance=terrain.dist(location(self.base),sq)
                if (power>=current_power or distance>10
                        or power+distance>=current_power+terrain.dist(location(self.base),location(self.target))):continue
                if navigation.next_step(self.land,location(self.base),sq,self.blocks()-{sq},max_steps=12) is None:continue
                if self.attack_on_arrival and self.arrival_target_blocker(
                        city, self.base, units, needs, set(excluded), power):
                    continue
                alternatives.append((power+distance,city['id'],city))
            if alternatives:
                old=location(self.target)
                self.target=min(alternatives,key=lambda item:item[:2])[2]
                self.approach=None
                self.emit('campaign_retargeted',turn,previous_target=old,target=location(self.target),
                          reason='weaker_reachable_city_while_assembling')
            excluded=set(excluded)
            current_power = self.enemy_strength(self.target, enemies, world)
            for role,names,quota in [('attacker',ATTACKERS,MAX_ATTACKERS),('escort',DEFENDERS,self.minimum_escorts)]:
                count=sum(r['role']==role for r in self.members.values())
                available=sorted(units,key=lambda u:(
                    not self.can_lead_arrival(u, current_power)
                    if self.attack_on_arrival and role=='attacker' else False,
                    u['type'] not in SIEGE if role=='attacker' else -strength([u],True),
                                                    terrain.dist(location(u),location(self.base)),
                                                    -u.get('attack' if role=='attacker' else 'defence',0),u['id']))
                for u in available:
                    if count>=quota:break
                    if role=='attacker' and count>=max(2,self.minimum_attackers):
                        power=strength([live[i] for i,r in self.members.items() if r['role']=='attacker'])
                        if (power>=self.launch_margin*self.enemy_strength(self.target,enemies,world)
                                and not (u['type'] in ATTACKERS and location(u)==location(self.base)
                                         and u['id'] not in excluded)):break
                    if u['id'] in self.members or u['id'] in excluded or u['type'] not in names:continue
                    if role=='attacker' and count==MAX_ATTACKERS-1:
                        power=strength([live[i] for i,r in self.members.items() if r['role']=='attacker'])
                        best=max((strength([v]) for v in units if v['type'] in ATTACKERS),default=0)
                        if (power+strength([u])<self.launch_margin*self.enemy_strength(self.target,enemies,world)
                                and strength([u])<best):continue
                    # Reserve parked troops, but they cannot satisfy the launch
                    # readiness check until activation is verified.
                    if u.get('busy'):continue
                    if terrain.dist(location(u),location(self.base))>8:continue
                    home=next((c for c in self.ours if location(c)==location(u)),None)
                    if home:
                        left=sum(v['type'] in DEFENDERS and v['id'] not in self.members and v['id']!=u['id']
                                 and location(v)==location(home) for v in units)
                        if left<needs.get(home['id'],2):continue
                    if location(u)!=location(self.base) and navigation.next_step(
                            self.land,location(u),location(self.base),self.blocks(),max_steps=12) is None:continue
                    self.members[u['id']]=dict(role=role,type=u['type']);count+=1
            army=[live[uid] for uid in self.members]
            attackers=[u for u in army if self.members[u['id']]['role']=='attacker']
            escorts=[u for u in army if self.members[u['id']]['role']=='escort']
            rally=self.assembly_square()
            progress=tuple(sorted((u['id'],location(u),bool(u.get('fortified') or u.get('sentry'))) for u in army))
            if progress!=getattr(self,'assembly_progress',None):
                self.assembly_progress=progress;self.last_assembly_progress=turn
            elif turn-getattr(self,'last_assembly_progress',turn)>=8:
                self.withdraw(turn,'assembly_no_progress')
                return
            if len(attackers)>=MAX_ATTACKERS and strength(attackers)<self.launch_margin*self.enemy_strength(self.target,enemies,world):
                weakest=min(attackers,key=lambda u:strength([u]))
                best=max((strength([u]) for u in units if u['type'] in ATTACKERS),default=0)
                if strength(attackers)-strength([weakest])+best>=self.launch_margin*self.enemy_strength(self.target,enemies,world):
                    self.members.pop(weakest['id']);attackers.remove(weakest);army.remove(weakest)
                    self.emit('campaign_replacement_needed',turn,unit_id=weakest['id'],unit_type=weakest['type'])
                else:
                    self.withdraw(turn,'force_budget_insufficient')
                    return
            has_lead = not self.attack_on_arrival or any(self.can_lead_arrival(u, current_power) for u in attackers)
            if (has_lead and len(attackers)>=self.minimum_attackers and len(escorts)>=self.minimum_escorts and all(location(u)==rally for u in army)
                    and all(not u.get('fortified') and not u.get('sentry') and not u.get('busy') for u in army)
                    and self.retained_defenders(self.base)>=needs.get(self.base['id'],2)
                    and strength(attackers)>=self.launch_margin*self.enemy_strength(self.target,enemies,world)):
                self.phase='march';self.launched=turn
                self.emit('campaign_launched',turn,target=location(self.target),members=dict(self.members))
            else:
                status=dict(target=location(self.target),staging=rally,
                    attackers=len(attackers),escorts=len(escorts),attack_strength=strength(attackers),
                    required_strength=self.launch_margin*self.enemy_strength(self.target,enemies,world),
                    home_guard=self.retained_defenders(self.base),required_guard=needs.get(self.base['id'],2),
                    members=[dict(unit_id=u['id'],unit_type=u['type'],position=location(u),
                                  parked=bool(u.get('fortified') or u.get('sentry'))) for u in army])
                if status!=getattr(self,'last_assembly_status',None):
                    self.last_assembly_status=status
                    self.emit('campaign_assembly_status',turn,**status)
        if self.phase=='march':
            attackers=[live[uid] for uid,r in self.members.items() if r['role']=='attacker']
            escorts=[live[uid] for uid,r in self.members.items() if r['role']=='escort']
            # The launch margin is deliberately higher than the retreat margin:
            # one lost attacker must not cancel a still-viable follow-up assault.
            if not escorts or not attackers or strength(attackers)<self.retreat_margin*self.enemy_strength(self.target,enemies,world):
                self.withdraw(turn,'escort_lost_or_force_outmatched',
                    no_escort=not escorts,no_attacker=not attackers,
                    attack_strength=strength(attackers),
                    required_strength=self.retreat_margin*self.enemy_strength(self.target,enemies,world),
                    target=location(self.target),
                    target_defenders=[u for u in enemies if location(u)==location(self.target)])

    def blocks(self):
        return {location(c) for c in self.cities if c['owner'] not in {c['owner'] for c in self.ours}}|{
            location(u) for u in self.enemies}

    def retained_defenders(self,city):
        return sum(u['type'] in DEFENDERS and u['id'] not in self.members
                   and location(u)==location(city) for u in self.units)

    def activation_ids(self):
        """Wake a reserved party only when it is viable and can leave home."""
        if self.phase!='assembly':return set()
        live={u['id']:u for u in self.units}
        army=[live[i] for i in self.members if i in live]
        attackers=[u for u in army if self.members[u['id']]['role']=='attacker']
        escorts=[u for u in army if self.members[u['id']]['role']=='escort']
        if self.mobilize_siege:
            # Siege is not the home garrison. Mobilize it now; reinforcements
            # can join at the forward rally rather than keeping everyone home.
            return {u['id'] for u in army if not u.get('busy')
                    and (u.get('fortified') or u.get('sentry'))
                    and all(self.retained_defenders(c)>=(1 if u['type'] in SIEGE else self.needs.get(c['id'],2))
                            for c in self.ours if location(c)==location(u))}
        if (len(attackers)<self.minimum_attackers or len(escorts)<self.minimum_escorts or
                strength(attackers)<self.launch_margin*self.enemy_strength(self.target,self.enemies,self.world)):
            return set()
        if any(self.retained_defenders(c)<self.needs.get(c['id'],2)
               for c in self.ours if any(location(u)==location(c) for u in army)):
            return set()
        gathered=all(location(u)==location(self.base) for u in army)
        return {u['id'] for u in army if not u.get('busy')
                and (u.get('fortified') or u.get('sentry'))
                and (gathered or location(u)!=location(self.base))}

    def demand(self,city,building):
        if self.phase=='hold' and city['id']==self.target['id']:
            defenders=sum(u['type'] in DEFENDERS and location(u)==location(city) for u in self.units)
            return 'escort' if defenders<max(2,self.needs.get(city['id'],2)) else None
        if self.phase!='assembly' or terrain.dist(location(city),location(self.base))>6:return None
        # Reserved escorts are not part of the garrison that must remain. Build
        # its replacement before repeatedly ordering an army that cannot depart.
        if self.retained_defenders(city)<self.needs.get(city['id'],2):return 'escort'
        attackers=[u for u in self.units if self.members.get(u['id'],{}).get('role')=='attacker']
        required=self.minimum_attackers
        if len(attackers)>=required and strength(attackers)<self.launch_margin*self.enemy_strength(self.target,self.enemies,self.world):
            required=min(MAX_ATTACKERS,len(attackers)+1)
        for role,quota in [('attacker',required),('escort',self.minimum_escorts)]:
            count=sum(r['role']==role for r in self.members.values())
            if count+building.get(role,0)<quota:return role
        return None

    def assembly_square(self, active_id=None, active_edges=()):
        if not self.mobilize_siege:return location(self.base)
        target = location(self.target)
        base = location(self.base)
        route_blocks = self.blocks()
        blocked = route_blocks | {location(c) for c in self.ours}
        edges = getattr(self, 'assembly_rejected_edges', {})
        origins = [(location(u), set(edges.get(u['id'], ())) | set(active_edges)
                    if u['id'] == active_id else edges.get(u['id'], ()))
                   for u in self.units if u['id'] in self.members]
        origins.append((base, ()))

        def reachable(square):
            return all(origin == square or navigation.next_step(
                self.land, origin, square, route_blocks, blocked_edges=rejected, max_steps=16) is not None
                for origin, rejected in origins)
        city_tiles={location(c) for c in self.cities}
        interceptors=[u for u in self.enemies if u['civ'] in self.hostile
                      and u.get('attack',0)>0 and location(u) not in city_tiles]
        # Do not choose a waiting square immediately beside a known field
        # attacker. In the recorded loss a Knight stood next to the rally.
        for u in interceptors:
            for dx in (-1,0,1):
                for dy in (-1,0,1):blocked.add(((u['x']+dx)%80,u['y']+dy))
        if (self.rally is not None and self.rally not in blocked and terrain.dist(self.rally,target)<=2
                and reachable(self.rally)):
            return self.rally
        choices=[]
        for dx in range(-2,3):
            for dy in range(-2,3):
                square=((target[0]+dx)%80,target[1]+dy)
                if (not 0<=square[1]<50 or square in blocked or not self.land.is_land(*square)):
                    continue
                choices.append((abs(terrain.dist(square,target)-2),terrain.dist(base,square),square))
        previous=self.rally
        self.rally = next((square for _, _, square in sorted(choices) if reachable(square)), None)
        goal = self.rally
        if goal is None and base not in route_blocks and reachable(base):
            goal = base
        if previous!=self.rally:
            self.emit('campaign_rally_changed',self.turn,previous=previous,
                      target=goal,
                      reason='initial_rally' if previous is None else 'previous_rally_unsafe_or_unreachable',
                      retasked_members=sorted(self.members))
            # A changed destination must not inherit a previous stall timer.
            self.assembly_progress=None
        return goal

    def field_exposure(self, *, include_cities=True):
        cities = {location(c) for c in self.cities}
        exposed = set()
        for enemy in self.enemies:
            if enemy['civ'] not in self.hostile or enemy.get('attack', 0) <= 0:
                continue
            if not include_cities and location(enemy) in cities:
                continue
            radius = 2 if enemy['type'] in {'Cavalry', 'Chariot', 'Knights', 'Armor'} else 1
            for dx in range(-radius, radius + 1):
                for dy in range(-radius, radius + 1):
                    exposed.add(((enemy['x'] + dx) % 80, enemy['y'] + dy))
        return exposed

    def can_lead_arrival(self, unit, screened_defence):
        return (unit['type'] in ARRIVAL_LEADERS
                and strength([unit]) >= self.launch_margin * screened_defence)

    def arrival_target_blocker(self, city, base, units, needs, excluded, screened_defence):
        if self.arrival_setup(location(city), location(base), self.blocks()) is None:
            return 'no_safe_arrival_window'
        recruits = self.reachable_recruits(base, units, needs, excluded)
        if not any(self.can_lead_arrival(unit, screened_defence) for _, unit in recruits):
            return 'no_viable_arrival_leader'
        return None

    def arrival_setup(self, target, anchor, blocked):
        """Find a screened staging tile and road into an adjacent attack tile."""
        field = self.field_exposure(include_cities=False)
        exposed = self.field_exposure()
        setups = []
        for dx, dy in navigation_directions():
            approach = ((target[0] + dx) % 80, target[1] + dy)
            if not 0 <= approach[1] < 50 or approach in blocked | field or not self.land.is_land(*approach):
                continue
            for sx, sy in navigation_directions():
                staging = ((approach[0] + sx) % 80, approach[1] + sy)
                if (not 0 <= staging[1] < 50 or staging in blocked | exposed
                        or terrain.dist(staging, target) != 2 or not self.land.is_land(*staging)):
                    continue
                # Start with connected roads. The full point required for
                # combat is separate from the movement into the attack tile.
                if hasattr(self.land, 'has') and self.land.has(*staging, 9) and self.land.has(*approach, 9):
                    setups.append((staging, approach))
        for staging, approach in sorted(setups, key=lambda pair: (terrain.dist(anchor, pair[0]), pair)):
            if staging == anchor or navigation.next_step(
                    self.land, anchor, staging, blocked | exposed, max_steps=16) is not None:
                return staging, approach
        return None

    def arrival_assault(self, unit, army, blocked, edges, pause):
        """Keep reserves back and verify the lead unit's movement before attacking."""
        here = location(unit)
        target = location(self.target)
        uid = unit['id']
        pending = getattr(self, 'arrival_commitment', None)
        if pending and pending[:2] == (self.turn, target):
            _, _, lead, origin, approach = pending
            if uid != lead:
                return pause('assault_reserve_holds', goal=origin)
            if here != approach or unit.get('moves', 0) < 1:
                return pause('assault_arrival_unverified', goal=approach)
            step = navigation.next_step(self.land, here, target, blocked - {target},
                                        blocked_edges=edges, max_steps=1)
            if step is None:
                return pause('assault_edge_blocked', goal=target)
            self.emit('campaign_arrival_attack_selected', self.turn, unit_id=uid, target=target)
            return step
        escort = min((u for u in army if self.members[u['id']]['role'] == 'escort'),
                     key=lambda u: u['id'], default=None)
        if escort is None:
            return pause('no_companion', goal=target)
        setup = self.arrival_setup(target, location(escort), blocked)
        if setup is None:
            return pause('no_safe_arrival_window', goal=target)
        staging, approach = setup
        self.approach = approach
        if any(location(u) != staging for u in army):
            return self.coordinated_march(unit, army, staging, blocked, edges, pause)
        if self.members[uid]['role'] != 'attacker':
            return pause('assault_reserve_holds', goal=staging)
        if unit.get('moves', 0) + 1e-9 < 1 + 1/3:
            return pause('insufficient_arrival_movement', goal=approach, required_movement=1 + 1/3)
        required_strength = self.launch_margin * self.enemy_strength(self.target, self.enemies, self.world)
        if strength([unit]) < required_strength:
            return pause('arrival_attacker_outmatched', goal=target, required_strength=required_strength)
        step = navigation.next_step(self.land, here, approach, blocked, blocked_edges=edges, max_steps=1)
        if step is None or (approach, target) in edges:
            return pause('assault_edge_blocked', goal=approach)
        self.arrival_commitment = (self.turn, target, uid, staging, approach)
        self.emit('campaign_arrival_step_selected', self.turn, unit_id=uid, origin=here,
                  approach=approach, target=target)
        return step

    def coordinated_march(self,unit,army,goal,blocked,edges,pause):
        """Escort leads one step; everyone joins it before another advance.

        Opt-in travel policy. Combat orders retain their existing checks.
        Movement affordability is conservative: a full point off roads, or
        one third on a verified connected road edge. Actual arrival is still
        observed by the controller before the next order is planned.
        """
        escorts=[u for u in army if self.members[u['id']]['role']=='escort']
        if not escorts:return pause('no_companion',goal=goal)
        leader=min(escorts,key=lambda u:u['id']);anchor=location(leader)
        here=location(unit)
        # A lost field defense can destroy the entire stack. Screen known
        # attackers even inside cities, since they can sortie on their turn.
        exposed = self.field_exposure()
        def ready(u):
            return u.get('moves',1)>0 and not any(u.get(k) for k in ('fortified','sentry','busy'))
        def yield_once(reason,can_progress):
            if getattr(self,'escort_defer_turn',None)!=self.turn:
                self.escort_defer_turn=self.turn;self.escort_deferred=set()
            defer=can_progress and unit['id'] not in self.escort_deferred
            if defer:self.escort_deferred.add(unit['id'])
            return pause(reason,action='defer' if defer else 'wait',goal=goal,
                         escort_id=leader['id'],escort_position=anchor)
        if unit['id']!=leader['id']:
            if here==anchor:
                return yield_once('escort_moves_first',ready(leader))
            # Followers only enter the tile already occupied by the escort.
            if terrain.dist(here,anchor)!=1:
                return pause('escort_reunion_out_of_range',goal=anchor,escort_id=leader['id'])
            if anchor in exposed:
                return pause('unsafe_field_stack',goal=anchor,escort_id=leader['id'])
            step=navigation.next_step(self.land,here,anchor,blocked,blocked_edges=edges,max_steps=1)
            if step is None:return pause('escort_reunion_route_blocked',goal=anchor)
        else:
            lagging=[u for u in army if u['id']!=leader['id'] and location(u)!=here]
            if lagging:
                return yield_once('escort_waits_for_arrivals',any(ready(u) for u in lagging))
            step=navigation.road_step(self.land,here,goal,blocked | exposed,blocked_edges=edges,max_steps=16)
            if step is None and exposed and navigation.next_step(
                    self.land,here,goal,blocked,blocked_edges=edges,max_steps=16) is not None:
                return pause('unsafe_field_stack',goal=goal,escort_id=leader['id'])
            if step is None:return pause('no_route_with_current_constraints',goal=goal,
                rejected_edges=list(edges),blocked_squares=sorted(blocked),route_search_limit=16)
            destination=((here[0]+step[0])%80,here[1]+step[1])
            road=hasattr(self.land,'has') and self.land.has(*here,9) and self.land.has(*destination,9)
            required=1/3 if road else 1
            unable=[u['id'] for u in army if not ready(u) or u.get('moves',1)+1e-9<required]
            if unable:
                return pause('party_movement_exhausted',goal=goal,unit_ids=unable,
                             required_movement=required,proposed_destination=destination)
        self.emit('campaign_escort_step',self.turn,unit_id=unit['id'],escort_id=leader['id'],
                  role=self.members[unit['id']]['role'],origin=here,
                  proposed_destination=((here[0]+step[0])%80,here[1]+step[1]),
                  verification='planner_order_not_verified_arrival')
        return step

    def order(self,unit,edges=()):
        uid=unit['id']
        if uid not in self.members:return None
        def pause(reason,action='wait',goal=None,**details):
            data=dict(unit_id=uid,unit_type=unit['type'],phase=self.phase,
                role=self.members[uid]['role'],origin=location(unit),
                target=location(self.target) if self.target else None,
                approach=self.approach,goal=goal,movement=unit.get('moves',1),
                reason=reason,action=action,
                members=[dict(unit_id=u['id'],role=self.members[u['id']]['role'],position=location(u),
                    movement=u.get('moves',1),parked=bool(u.get('fortified') or u.get('sentry')))
                    for u in self.units if u['id'] in self.members],**details)
            # Suppress identical consecutive decisions within a turn only.
            if getattr(self,'wait_trace_turn',None)!=self.turn:
                self.wait_trace_turn=self.turn;self.wait_traces={}
            if self.wait_traces.get(uid)!=data:
                self.wait_traces[uid]=data
                self.emit('campaign_order_blocked',self.turn,**data)
            return action
        if self.uncertain:return pause('unit_identity_unconfirmed')
        here=location(unit);role=self.members[uid]['role'];blocked=self.blocks()
        live={u['id']:u for u in self.units}
        army=[live[i] for i in self.members if i in live]
        committed = getattr(self, 'arrival_commitment', None)
        arrival = self.phase == 'march' and getattr(self, 'attack_on_arrival', False)
        if (arrival and committed and committed[:2] == (self.turn, location(self.target))):
            return self.arrival_assault(unit, army, blocked, edges, pause)
        if self.phase in ('assembly','march') and role=='attacker' and unit.get('moves',1)>=1:
            # A marching army must be allowed to hit a nearby interceptor,
            # instead of waiting beside it while considering only city orders.
            city_tiles={location(c) for c in self.cities}
            targets=[]
            for enemy in self.enemies:
                square=location(enemy)
                if (enemy['civ'] not in self.hostile or enemy['type'] not in ATTACKERS|DEFENDERS
                        or square in city_tiles or terrain.dist(here,square)!=1):continue
                defenders=[e for e in self.enemies if location(e)==square]
                defense=max((strength([e],True) for e in defenders),default=0)
                if self.world.terrain(*square) in {terrain.FOREST,terrain.HILLS,terrain.MOUNTAINS,terrain.RIVER}:defense*=2
                if strength([unit])<1.5*defense:continue
                step=navigation.next_step(self.land,here,square,blocked-{square},blocked_edges=edges,max_steps=1)
                if step is not None:targets.append((defense,square,step))
            if targets:
                _,square,step=min(targets)
                self.emit('campaign_interception_selected',self.turn,unit_id=uid,target=square)
                return step
        if arrival:
            return self.arrival_assault(unit, army, blocked, edges, pause)
        if self.phase in ('assembly','retreat','hold'):
            goal=self.assembly_square(uid, edges) if self.phase=='assembly' else location(min(self.ours,key=lambda c:terrain.dist(here,location(c))))
            if goal is None:return pause('no_common_assembly_route')
            if self.phase=='hold':goal=location(self.target)
            if here==goal:
                return 'fortify' if self.phase=='hold' and role=='escort' else pause('at_'+self.phase+'_destination',goal=goal)
        elif self.phase=='march':
            target=location(self.target)
            # Everyone takes the same approach. Independent shortest routes for
            # the escort and siege units can pull the formation in two directions.
            if self.approach is None or self.approach in blocked:
                adjacent=[((target[0]+dx)%80,target[1]+dy) for dx,dy in navigation_directions()
                          if 0<=target[1]+dy<50]
                adjacent=[p for p in adjacent if self.land.is_land(*p) and p not in blocked
                          and (p==location(self.base) or navigation.next_step(
                              self.land,location(self.base),p,blocked,max_steps=16) is not None)]
                if not adjacent:return pause('no_reachable_approach',goal=target,route_search_limit=16)
                self.approach=min(adjacent,key=lambda p:(terrain.dist(location(self.base),p),p))
            goal=self.approach
            if here==goal:
                if role=='escort':return pause('escort_holding_approach',goal=goal)
                # Siege attacks with a full movement point. Wait for the escort
                # at the staging square and let the strongest ready attacker lead.
                escorts=[u for u in army if self.members[u['id']]['role']=='escort']
                if not any(location(u)==here for u in escorts):return pause('escort_not_at_assault_square',goal=goal)
                ready=[u for u in army if self.members[u['id']]['role']=='attacker'
                       and location(u)==here and u.get('moves',1)>=1
                       and not u.get('fortified') and not u.get('sentry')]
                if not ready or unit.get('moves',1)<1:return pause('insufficient_movement' if unit.get('moves',1)<1 else 'no_ready_attacker',goal=goal)
                lead=max(ready,key=lambda u:(strength([u]),u['type'] in SIEGE,-u['id']))
                if lead['id']!=uid:return pause('stronger_attacker_first',action='defer',goal=target,lead_unit_id=lead['id'])
                goal=target;blocked.discard(goal)
        else:return None
        if self.phase=='march' and self.escort_coordination and goal!=location(self.target):
            return self.coordinated_march(unit,army,goal,blocked,edges,pause)
        step=navigation.road_step(self.land,here,goal,blocked,blocked_edges=edges,max_steps=16)
        if step is None:return pause('no_route_with_current_constraints',goal=goal,
            rejected_edges=list(edges),blocked_squares=sorted(blocked),route_search_limit=16)
        dest=((here[0]+step[0])%80,here[1]+step[1])
        if self.phase=='march':
            companions=[u for u in army if self.members[u['id']]['role']!=role]
            if not companions or any(terrain.dist(dest,location(u))>1 for u in companions):
                return pause('no_companion' if not companions else 'formation_spacing',goal=goal,
                    proposed_destination=dest,companion_distances=[dict(unit_id=u['id'],distance=terrain.dist(dest,location(u))) for u in companions])
        return step


def navigation_directions():
    return [(x,y) for y in (-1,0,1) for x in (-1,0,1) if x or y]
