import unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
import city_roads as R
import terrain as T
from civbot import Bot


def world(land,roads=()):
    raw=bytearray(T.PAGE_W*200)
    for y in range(T.H):
        for x in range(T.W):raw[y*T.PAGE_W+x]=T.OCEAN
    for x,y in land:raw[y*T.PAGE_W+x]=T.GRASSLAND
    for x,y in roads:raw[(100+y)*T.PAGE_W+x]=T.ROAD
    return T.WorldMap(bytes(raw))


class CityRoadTests(unittest.TestCase):
    def test_reinforcement_timing_records_existing_journey_without_resetting(self):
        b=Bot.__new__(Bot);b.recorder=Mock();b.turns_seen=set(range(10));unit=dict(id=3)
        b.record_reinforcement(unit,'Rome',(10,10),'weak_city')
        b.turns_seen=set(range(12));b.record_reinforcement(unit,'Rome',(11,10),'weak_city')
        b.turns_seen=set(range(14));b.record_reinforcement(unit,'Rome',(13,10),'arrival',arrived=True)
        self.assertEqual(b.recorder.event.call_count,2)
        self.assertEqual(b.recorder.event.call_args.kwargs['elapsed_turns'],4)
        self.assertEqual(b.recorder.event.call_args.kwargs['reason'],'weak_city')

    def setUp(self):
        self.cities=[dict(id=i,owner=1,x=x,y=10,size=3,name=str(i)) for i,x in enumerate((10,15))]
        self.land=[(x,10) for x in range(10,16)]

    def test_missing_link_completed_link_and_existing_work(self):
        w=world(self.land,[(x,10) for x in (11,12,14)])
        self.assertEqual(R.plan(w,(10,10),self.cities)['square'],(13,10))
        self.assertEqual(R.connected_pairs(w,self.cities)['connected_pairs'],0)
        w=world(self.land,[(x,10) for x in range(11,15)])
        self.assertIsNone(R.plan(w,(10,10),self.cities))
        self.assertEqual(R.connected_pairs(w,self.cities)['connected_pairs'],1)
        self.assertIsNone(R.plan(world(self.land),(10,10),self.cities,blocked={(12,10)}))
        self.assertIsNone(R.plan(world([(10,10),(15,10)]),(10,10),self.cities))

    def test_wrap_foreign_danger_and_unsupported_terrain(self):
        cs=[dict(x=x,y=10) for x in (78,2)]
        w=world([(x,10) for x in (78,79,0,1,2)])
        self.assertEqual(R.plan(w,(78,10),cs)['square'],(79,10))
        blocked=R.danger_blocks([dict(owner=2,x=0,y=10)],[],1)
        self.assertIn((79,10),blocked)
        self.assertIsNone(R.plan(w,(78,10),cs,blocked=blocked))
        raw=bytearray(w.raw);raw[10*T.PAGE_W]=T.RIVER;w=T.WorldMap(raw)
        self.assertIsNone(R.plan(w,(78,10),cs))

    def test_skip_taken_and_do_not_build_shortcuts_on_connected_network(self):
        w=world(self.land)
        p=R.plan(w,(10,10),self.cities,taken={(11,10)},skip={((12,10),'road')})
        self.assertEqual(p['square'],(13,10))
        detour=[(10,10),(10,11),(11,12),(12,13),(13,12),(14,11),(15,10)]
        w=world(self.land+detour,detour)
        self.assertIsNone(R.plan(w,(10,10),self.cities))

    def bot(self,settlers=2):
        b=Bot.__new__(Bot);b.city_roads_policy='early';b.state=object();b.site_targets={}
        b.worker_ids=set();b.worker_jobs={};b.bad_jobs=set();b.turns_seen={1};b.free_sites=2
        units=[dict(id=i,type='Settlers',x=11,y=10,civ=1) for i in range(settlers)]
        s=SimpleNamespace(cities=lambda *args:self.cities,units=lambda *args:units)
        b.snap=Mock(return_value=s);b.my_civ=Mock(return_value=1)
        b.active_map_pos=Mock(return_value=units[-1]);b.route_blocks=Mock(return_value=set())
        b.recorder=Mock();b.march_keys=Mock(return_value=['kp6'])
        return b,world(self.land)

    def test_spare_settler_roads_but_sole_founder_and_assigned_sites_are_preserved(self):
        b,w=self.bot()
        with patch('civbot.terrain.read_map',return_value=w):
            self.assertEqual(b.city_road_plan(None,(1,1),set(),None),['r','space'])
        self.assertEqual(b.pending_job,(1,(11,10),'road'))
        self.assertEqual(b.recorder.event.call_args.args[0],'city_road_assignment')
        for change in ('sole','site','off'):
            b,w=self.bot(1 if change=='sole' else 2)
            if change=='site':b.site_targets[1]=(30,30)
            if change=='off':b.city_roads_policy='off'
            with patch('civbot.terrain.read_map',return_value=w):
                self.assertIsNone(b.city_road_plan(None,(1,1),set(),None),change)

    def test_only_one_link_builder_and_safe_route_blocks_reach_movement(self):
        b,w=self.bot();b.road_jobs={0:((14,10),((10,10),(15,10)))}
        with patch('civbot.terrain.read_map',return_value=w):
            self.assertIsNone(b.city_road_plan(None,(1,1),set(),None))
        b,w=self.bot();b.active_map_pos.return_value.update(x=10)
        with patch('civbot.terrain.read_map',return_value=w):
            self.assertEqual(b.city_road_plan(None,(1,1),set(),None),['kp6'])
        self.assertIn('extra_blocked',b.march_keys.call_args.kwargs)

    def test_third_city_still_reserves_sole_founder(self):
        b,w=self.bot(1)
        self.cities.append(dict(id=2,owner=1,x=20,y=10,size=2,name='2'))
        with patch('civbot.terrain.read_map',return_value=w):
            self.assertIsNone(b.city_road_plan(None,(1,1),set(),None))
        self.assertFalse(getattr(b,'road_jobs',{}))


if __name__=='__main__':unittest.main()
