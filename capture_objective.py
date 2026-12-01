"""Read-only ownership proof for two distinct conquests in one episode."""

def key(city):return city['id'],city['x'],city['y']

class Tracker:
    def __init__(self):
        self.previous=None;self.ever_owned=set();self.captures={};self.native=None
        self.held_since=None;self.goal_reached=False;self.attacks={};self.last_metrics=None;self.year=None

    def event(self,event):
        kind=event.get('type')
        if kind in ('campaign_attack_order','opportunistic_assault_selected','counterattack_order'):
            target=event.get('target')
            if isinstance(target,(list,tuple)) and len(target)==2 and self.native is not None:
                self.attacks[tuple(target)]=self.native
        if kind!='observation' or not event.get('periodic',True) or not event.get('observation'):return
        o=event['observation'];tick=o.get('native_turn');clock=o.get('clock',{})
        if type(tick) is not int or clock.get('native_turn')!=tick or not o.get('city_danger',{}).get('available'):return
        if self.native is not None and tick<=self.native:return
        gap=self.native is not None and tick!=self.native+1
        me=o['civ'];cities=o['cities'];own={key(c):c for c in cities}
        world={key(c):c['owner'] for c in o['city_danger']['world_cities']}
        if self.previous is not None:
            for k,c in own.items():
                old=self.previous.get(k)
                # A genuine first acquisition from another civilization.
                # Founding, tribal cities, barbarian owner zero and recaptures
                # of any city already ours in this episode do not add a goal.
                if old in range(1,8) and old!=me and k not in self.ever_owned:
                    recent=self.attacks.get(k[1:])
                    army=[u for u in o['units'] if (u['x'],u['y'])==k[1:] and u.get('attack',0)>0 and u['type'] not in ('Settlers','Diplomat','Caravan')]
                    self.captures[k]=dict(city_key=k,city=c['name'],previous_owner=old,captured_native_turn=tick,
                        year=o['year'],evidence='decoded_foreign_to_own_ownership_transition',
                        combat_corroborated=bool(recent is not None and 0<=tick-recent<=3 or army),
                        army_at_capture=[dict(id=u['id'],type=u['type']) for u in army])
        self.ever_owned.update(own);self.previous=world;self.native=tick;self.year=o['year'];self.last_metrics=o.get('metrics')
        held={k for k,c in self.captures.items() if k in own and c['combat_corroborated']}
        if len(held)>=2:
            if gap or self.held_since is None:self.held_since=tick
            if tick-self.held_since>=10:self.goal_reached=True
        else:self.held_since=None
        self.currently_held=held

    def status(self):
        return dict(native_turn=self.native,year=self.year,metrics=self.last_metrics,
            distinct_enemy_cities_captured=len(self.captures),
            combat_corroborated_captures=sum(c['combat_corroborated'] for c in self.captures.values()),
            currently_held=sorted(getattr(self,'currently_held',set())),both_held_since=self.held_since,
            both_observed_held_turns=0 if self.held_since is None else self.native-self.held_since,
            two_city_capture_target=len(self.captures)>=2,two_city_retention_goal=self.goal_reached,captures=list(self.captures.values()),
            limits='Observed native boundaries; not a Civilization victory. Capture counts never combine separate games. Missing clocks/ownership data do not establish success.')
