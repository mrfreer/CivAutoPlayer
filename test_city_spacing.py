import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
import sites
import terrain
from civbot import Bot


class CitySpacingTests(unittest.TestCase):
    def setUp(self):
        self.world = SimpleNamespace(is_land=lambda *a: True,
                                     terrain=lambda *a: terrain.GRASSLAND)

    def test_four_tile_minimum_including_diagonal_foreign_and_wrap(self):
        city = dict(x=10, y=10)
        for sq in ((13, 10), (13, 13), (10, 7)):
            self.assertFalse(sites.valid(self.world, sq, [city], []))
        for sq in ((14,10),(14,14),(10,6)):
            self.assertTrue(sites.valid(self.world, sq, [city], [city]))
        self.assertFalse(sites.valid(self.world, (2, 10), [dict(x=79, y=10)], []))
        self.assertTrue(sites.valid(self.world,(3,10),[dict(x=79,y=10)],[]))

    def bot(self, here, cities, uid=7):
        b = Bot.__new__(Bot)
        unit = dict(id=7, x=here[0], y=here[1], moves=1,
                    type='Settlers', busy=False, fortified=False)
        state = SimpleNamespace(cities=lambda *a: cities, units=lambda *a: [unit])
        b.snap = Mock(return_value=state)
        b.my_civ = Mock(return_value=1)
        b.state = object()
        b.moving_unit_id = uid
        return b

    def test_final_found_check_rejects_close_and_accepts_spaced_location(self):
        city = dict(x=10, y=10)
        with patch('civbot.terrain.read_map', return_value=self.world):
            self.assertFalse(self.bot((13, 10), [city]).can_found_city())
            self.assertTrue(self.bot((14, 10), [city]).can_found_city())
            self.assertTrue(self.bot((15, 10), [city]).can_found_city())
            self.assertFalse(self.bot((15, 10), [city], uid=None).can_found_city())
            self.assertTrue(self.bot((15, 10), [], uid=None).can_found_city())

    def test_missing_location_never_blindly_founds(self):
        b = Bot.__new__(Bot)
        b.site_plan = Mock(return_value=None)
        self.assertEqual(b.settler_plan(object(), None, set(), object()), ['space'])

    def test_ordinary_land_at_four_tiles_unlocks_expansion(self):
        # A small island has usable land exactly four tiles from the capital.
        # Five-tile spacing incorrectly leaves this layout with no sites.
        raw=bytearray([terrain.OCEAN]*(320*200))
        for x in range(10,15):raw[10*320+x]=terrain.GRASSLAND
        world=terrain.WorldMap(raw);city=dict(x=10,y=10)
        with patch('sites.MIN_DIST',5):
            self.assertIsNone(sites.best_site(world,(10,10),[city],[city]))
        self.assertEqual(sites.best_site(world,(10,10),[city],[city]),(14,10))
        audit=sites.audit_nearby(world,[city],[city])
        self.assertEqual([t['location'] for t in audit['eligible_tiles']],[(14,10)])
        self.assertEqual(audit['rejection_counts']['city_spacing'],4)
        # Once occupied/reserved, the site cannot be assigned again.
        self.assertIsNone(sites.best_site(world,(10,10),[city],[city],taken=[(14,10)]))

    def test_poor_center_and_unreachable_land_remain_rejected(self):
        raw=bytearray([terrain.OCEAN]*(320*200))
        raw[10*320+10]=terrain.GRASSLAND
        raw[10*320+14]=terrain.GRASSLAND
        raw[10*320+15]=terrain.TUNDRA
        world=terrain.WorldMap(raw);city=dict(x=10,y=10)
        self.assertEqual(sites.rejection_reason(world,(15,10),[city],[city]),
                         'unsuitable_center_terrain')
        audit=sites.audit_nearby(world,[city],[city])
        self.assertEqual(audit['rejection_counts']['not_land_reachable'],1)
        self.assertFalse(audit['eligible_tiles'])

    def test_missing_state_cannot_authorize_founding(self):
        b = self.bot((15, 10), [])
        b.snap.return_value = None
        self.assertFalse(b.can_found_city())

    def test_failed_capital_build_routes_away_from_rejected_site(self):
        b = self.bot((15, 10), [])
        b.turns_seen = []
        b.capital_build_pending = (1, (15, 10))
        b.route_blocks = Mock(return_value=set())
        b.march_keys = Mock(return_value=['kp6'])
        self.world.yield_of = lambda *args: (1, 1, 1)
        with patch('civbot.terrain.read_map', return_value=self.world):
            b.check_capital_build(None)
            self.assertEqual(b.site_plan(None, None, set(), None), ['kp6'])
        self.assertNotEqual(b.march_keys.call_args.args[1], (15, 10))

    def test_city_at_pending_site_confirms_capital(self):
        b = self.bot((15, 10), [dict(x=15, y=10)])
        b.capital_build_pending = (1, (15, 10))
        b.check_capital_build(None)
        self.assertIsNone(b.capital_build_pending)
        self.assertFalse(hasattr(b, 'capital_rejected_sites'))

    def test_ambiguous_active_settlers_do_not_choose_first_candidate(self):
        b = Bot.__new__(Bot)
        units = [dict(id=i, x=10, y=10, type='Settlers', moves=1,
                      busy=False, fortified=False) for i in (1, 2)]
        s = SimpleNamespace(units=lambda *a: units,
                            cities=lambda: [dict(x=10, y=10)])
        self.assertIsNone(b.active_map_pos(s, 1, 'Settlers', (1, 1), {(1, 1)}))


if __name__ == '__main__':
    unittest.main()
