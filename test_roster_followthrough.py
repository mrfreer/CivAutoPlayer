import unittest
from types import SimpleNamespace
from unittest.mock import Mock
import gamestate
import campaign
import production
import unit_roster
from civbot import Bot


class HiddenCityUnits(unittest.TestCase):
    def snapshot(self, tick, owner, kind, cache, seen):
        class Sample(gamestate.Snapshot):
            @property
            def native_turn(self):return tick
            def cities(self):return [dict(id=0,x=10,y=12,owner=owner)]
            def unit_type(self,k):return dict(name='Phalanx',attack=1,defence=2)
        s=Sample(b'',cache,set(),seen)
        data=bytearray(8*128*12);off=128*12
        data[off:off+12]=bytes([8,10,12,kind,3,0,0,0,0,0,0,0])
        s.field=lambda name:bytes(data)
        return s

    def test_hidden_guard_ages_without_cache_refresh_and_foreign_city_invalidates(self):
        cache={};seen={}
        direct=self.snapshot(10,1,2,cache,seen).units(1)[0]
        self.assertEqual(direct['identity_source'],'memory_type')
        fresh=self.snapshot(11,1,255,cache,seen).units(1)[0]
        self.assertTrue(unit_roster.usable(fresh))
        stale=self.snapshot(14,1,255,cache,seen).units(1)[0]
        self.assertFalse(unit_roster.usable(stale))
        self.assertEqual(seen[(1,0)],10)
        self.assertEqual(self.snapshot(15,2,255,cache,seen).units(1),[])
        self.assertNotIn((1,0),cache)
        self.assertEqual(self.snapshot(16,1,255,cache,seen).units(1),[])

    def test_unknown_clock_cannot_make_cached_guard_fresh(self):
        cache={(1,0):(2,10,12)}
        u=self.snapshot(None,1,255,cache,{}).units(1)[0]
        self.assertFalse(unit_roster.usable(u))


class Followthrough(unittest.TestCase):
    def test_unchanged_failed_visits_back_off_but_identity_stays_stale(self):
        policy=unit_roster.RefreshSchedule()
        city=dict(id=0,name='Rome',x=10,y=12)
        roster=[dict(id=1,type='Phalanx',identity_last_seen_native=1,
                     identity_source='cached_city_type',identity_age_turns=8)]
        visits=[t for t in range(10,61) if policy.request(city,roster,t)]
        self.assertEqual(visits,[10,13,19,31,55])
        self.assertFalse(unit_roster.usable(roster[0]))

    def test_roster_changes_and_new_confirmation_reset_backoff(self):
        policy=unit_roster.RefreshSchedule();city=dict(id=0,name='Rome',x=10,y=12)
        roster=[dict(id=1,type='Phalanx',identity_last_seen_native=1)]
        for t in (10,13,19):self.assertTrue(policy.request(city,roster,t))
        self.assertFalse(policy.request(city,roster,20))
        roster.append(dict(id=2,type='Catapult',identity_last_seen_native=20))
        self.assertTrue(policy.request(city,roster,20))
        self.assertEqual(policy.visits[(0,10,12)]['attempts'],1)
        roster[0]['identity_last_seen_native']=21
        self.assertTrue(policy.request(city,roster,21))

    def test_new_threat_bypasses_backoff_then_retains_short_throttle(self):
        policy=unit_roster.RefreshSchedule();city=dict(id=0,name='Rome',x=10,y=12)
        roster=[dict(id=1)]
        for t in (10,13,19):policy.request(city,roster,t)
        self.assertTrue(policy.request(city,roster,20,urgent=True))
        self.assertFalse(policy.request(city,roster,21,urgent=True))
        self.assertTrue(policy.request(city,roster,23,urgent=True))
        self.assertFalse(policy.request(city,roster,24,urgent=False))
        self.assertTrue(policy.request(city,roster,25,urgent=True))

    def test_refresh_backoff_is_separate_for_each_city_and_resets_on_new_game(self):
        policy=unit_roster.RefreshSchedule();roster=[dict(id=1)]
        a=dict(id=0,name='Rome',x=10,y=12);b=dict(id=1,name='Veii',x=12,y=12)
        self.assertTrue(policy.request(a,roster,10));self.assertTrue(policy.request(b,roster,10))
        self.assertTrue(policy.request(a,roster,1))

    def context(self,**changes):
        c=dict(defenders=2,modern=2,n_cities=4,settlers=0,size=5,capital=False,
               disorder=False,coastal=True,threatened=True,supported=4,cap=4,
               role='builder',city_target=4,free_sites=0,garrison_target=3)
        c.update(changes);return c

    def test_support_full_under_siege_builds_walls_instead_of_market(self):
        self.assertEqual(production.choose_by_rules(['Phalanx','MarketPlace','City Walls'],self.context()),'City Walls')

    def test_riot_relief_precedes_walls_and_ordinary_project_protection(self):
        self.assertEqual(production.choose_by_rules(['Temple','City Walls','MarketPlace'],self.context(disorder=True)),'Temple')
        self.assertFalse(Bot.protect_project(dict(production=240,shields=90,disorder=True),[dict(type='Legion')],[]))

    def test_wait_records_unit_reason_and_deduplicates_same_turn(self):
        b=Bot.__new__(Bot);b.turns_seen={1};b.recorder=Mock()
        u=dict(id=3,type='Catapult',x=10,y=12)
        b.record_attacker_wait(u,'home_guard_shortage');b.record_attacker_wait(u,'home_guard_shortage')
        self.assertEqual(b.recorder.event.call_count,1)
        b.turns_seen.add(2);b.record_attacker_wait(u,'home_guard_shortage')
        self.assertEqual(b.recorder.event.call_args.kwargs['consecutive_turns'],2)

    def test_stale_guard_is_not_used_as_defensive_strength(self):
        b=Bot.__new__(Bot);b.NON_COMBAT=set()
        stale=dict(id=1,type='Phalanx',x=10,y=12,defence=2,
                   identity_source='cached_city_type',identity_age_turns=8)
        s=SimpleNamespace(units=lambda me:[stale])
        self.assertEqual(b.city_defenders(s,1,dict(x=10,y=12)),[])

    def test_stale_roster_visit_does_not_request_production_change(self):
        b=Bot.__new__(Bot);b.state=object();b.recorder=Mock();b.open_city=Mock(return_value=True)
        city=dict(id=0,name='Rome',x=10,y=12)
        stale=dict(id=1,x=10,y=12,identity_source='cached_city_type',identity_age_turns=8)
        s=SimpleNamespace(native_turn=9,cities=lambda me:[city],units=lambda me:[stale])
        self.assertTrue(b.review_stale_roster(object(),s,1))
        self.assertFalse(b.want_change)
        self.assertEqual(b.roster_review,(0,10,12))
        self.assertFalse(b.review_stale_roster(object(),s,1))

    def test_failed_open_is_throttled_and_roster_change_retries_immediately(self):
        b=Bot.__new__(Bot);b.state=object();b.recorder=Mock();b.open_city=Mock(return_value=False)
        city=dict(id=0,name='Rome',x=10,y=12)
        stale=dict(id=1,x=10,y=12,identity_source='cached_city_type',identity_age_turns=8)
        units=[stale];s=SimpleNamespace(native_turn=10,cities=lambda me:[city],units=lambda me:units)
        for t in range(10,25):
            s.native_turn=t;b.review_stale_roster(object(),s,1)
        self.assertEqual(b.open_city.call_count,3)
        units.append(dict(id=2,x=10,y=12,type='Militia'))
        b.review_stale_roster(object(),s,1)
        self.assertEqual(b.open_city.call_count,4)

    def test_assembly_without_progress_recovers_before_fifty_turn_budget(self):
        p=campaign.Campaign()
        home=dict(id=0,owner=1,x=10,y=10);target=dict(id=1,owner=2,x=14,y=10)
        def u(i,name):return dict(id=i,civ=1,type=name,x=10,y=10,attack=6 if name=='Catapult' else 1,defence=2)
        units=[u(i,'Phalanx') for i in range(3)]+[u(3,'Catapult')]
        enemy=[dict(u(9,'Militia'),civ=2,x=14)]
        land=SimpleNamespace(is_land=lambda *a:True,terrain=lambda *a:0)
        known={(x,y):'L' for x in range(9,16) for y in range(8,13)}
        for t in range(9):p.update([home,target],units,enemy,dict(me=1,hostile={2},mobilize_siege=True),land,known,{0:2},t)
        self.assertTrue(any(e.get('reason')=='assembly_no_progress' for e in p.events))


if __name__=='__main__':unittest.main()
