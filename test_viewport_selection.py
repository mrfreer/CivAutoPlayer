import unittest
from unittest.mock import Mock,patch
from civbot import UnitInfo,GameTurnChanged
import test_quick_selection as fixtures
import quick_selection


class ViewportSelectionTests(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.QuickSelectionTests();self.f.setUp()
        self.f.lease.reuse_viewport=True

    def test_new_identical_stacked_unit_is_resolved_from_fresh_selector(self):
        f=self.f;f.uid=2
        self.assertEqual(f.verify(),((10,8),'verified'))
        self.assertEqual(f.lease.uid,1)  # verification alone cannot change the order target

    def test_new_type_is_allowed_only_when_new_panel_matches_new_selected_record(self):
        f=self.f;f.units[1]['type']='Catapult'
        f.lease=quick_selection.Lease.create(f.s,1,f.units[0],f.registry,f.image,(10,8),100,reuse_viewport=True)
        f.uid=2
        self.assertIsNone(f.verify()[0])
        self.assertEqual(f.verify(info=UnitInfo(['Romans','Catapult','Moves: 1','Rome']))[0],(10,8))

    def test_new_unit_outside_cached_view_or_ineligible_is_rejected(self):
        f=self.f;f.uid=2
        for changes in ({'x':70},{'moves':0},{'busy':True},{'fortified':True},{'home':8}):
            old=dict(f.units[1]);f.units[1].update(changes)
            self.assertIsNone(f.verify()[0],changes)
            f.units[1]=old

    def test_unreadable_selected_id_and_changed_turn_still_reject(self):
        f=self.f;f.uid=None
        self.assertEqual(f.verify()[1],'selected_unit_unreadable')
        f.uid=2;f.s.native_turn+=1
        self.assertEqual(f.verify()[1],'turn_or_roster_changed')

    def test_cross_unit_success_updates_exact_input_target_after_two_samples(self):
        f=self.f;f.uid=2;b=f.bot()
        with patch('civbot.time.monotonic',return_value=101),patch('civbot.time.sleep'):
            result=b.read_unit_selection()
        self.assertIsNone(result[-1]);self.assertEqual(b.selection_lease.uid,2)
        b.locate_active.assert_not_called();b.press.assert_not_called()
        hits=[c.kwargs for c in b.recorder.event.call_args_list if c.args==('selection_quick_verified',)]
        self.assertEqual([(h['previous_unit_id'],h['unit_id'],h['cross_unit']) for h in hits],[(1,2,True)])
        b.hwnd=123;b.game_clock=type('Clock',(),{'current':10,'__len__':lambda s:1})()
        b.sync_game_clock=Mock(return_value=f.s);b.quick_input_unit=(1,2,f.lease.state)
        b.guard_game_input(123)
        f.uid=1
        with self.assertRaises(GameTurnChanged):b.guard_game_input(123)

    def test_midcheck_selector_change_falls_back_without_transferring_lease(self):
        f=self.f;f.uid=2;b=f.bot();calls=[]
        def grab():
            calls.append(1)
            if len(calls)==2:f.uid=1
            return f.frame()
        b.grab=Mock(side_effect=grab)
        with patch('civbot.time.monotonic',return_value=101),patch('civbot.time.sleep'):
            b.read_unit_selection()
        b.locate_active.assert_called_once();self.assertIsNone(b.selection_lease)
        self.assertEqual(f.lease.uid,1);b.press.assert_not_called()


if __name__=='__main__':unittest.main()
