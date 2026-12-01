import unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
from civbot import Bot,BotStop,UnitInfo
import unit_readiness as R
import test_quick_selection as fixtures


class UnitReadinessTests(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.QuickSelectionTests();self.f.setUp()
        self.b=self.f.bot();self.b.unit_readiness_enabled=True;self.b.should_stop=Mock(return_value=False)
        self.b.snapshot=Mock();self.b.sync_game_clock=Mock(return_value=self.f.s)
        self.b.selection_retry=Mock();self.b.selection_acquired=Mock()
        self.now=100.0

    def frame(self,popup=False,end=False,blank=False):
        f=self.f.frame(popup);f.end_of_turn=lambda:end
        if blank:f.panel_lines=lambda:['']*8
        return f

    def sleep(self,seconds):self.now+=seconds

    def gate(self,frame=None):
        frame=frame or self.frame()
        with patch('civbot.time.monotonic',side_effect=lambda:self.now),patch('civbot.time.sleep',side_effect=self.sleep):
            return self.b.wait_unit_readiness(frame,UnitInfo(frame.panel_lines()),self.f.s,1)

    def test_ready_own_unit_needs_no_poll_and_readable_exhausted_unit_is_not_blocked(self):
        self.assertEqual(self.gate()[-1],'ready');self.b.sync_game_clock.assert_not_called()
        self.assertEqual(R.classify(UnitInfo(['Romans','Settlers','Moves: 0','Rome']),self.f.s,1),'ready')
        self.b.press.assert_not_called()

    def test_unreadable_selector_waits_for_fresh_ready_state_without_input(self):
        self.f.uid=None
        def sync(**kw):self.f.uid=1;return self.f.s
        self.b.sync_game_clock.side_effect=sync;self.b.grab=Mock(return_value=self.frame())
        self.assertEqual(self.gate()[-1],'ready')
        self.assertAlmostEqual(self.now,100+R.POLL_SECONDS)
        self.b.press.assert_not_called();self.b.locate_active.assert_not_called()

    def test_pending_pass_is_bounded_and_does_not_recover_with_a_key(self):
        self.f.uid=None;self.b.grab=Mock(return_value=self.frame())
        self.assertEqual(self.gate()[-1],'pending')
        self.assertLessEqual(self.now-100,R.PASS_SECONDS+R.POLL_SECONDS+.001)
        self.b.press.assert_not_called();self.b.selection_retry.assert_not_called()

    def test_dialog_and_end_turn_yield_to_top_level_handlers(self):
        for frame in (self.frame(popup=True),self.frame(end=True,blank=True)):
            self.assertIn(self.gate(frame)[-1],('scene_changed','end_of_turn'))
        self.b.press.assert_not_called();self.b.locate_active.assert_not_called()

    def test_dialog_appearing_during_wait_yields_without_acknowledging(self):
        self.f.uid=None;self.b.grab=Mock(return_value=self.frame(popup=True))
        self.assertEqual(self.gate()[-1],'scene_changed');self.b.press.assert_not_called()

    def test_native_turn_change_defers_and_horizon_exception_is_preserved(self):
        self.f.uid=None
        def sync(**kw):self.f.s.native_turn+=1;return self.f.s
        self.b.sync_game_clock.side_effect=sync;self.b.grab=Mock(return_value=self.frame())
        self.assertEqual(self.gate()[-1],'native_turn_changed')
        self.b.sync_game_clock=Mock(side_effect=BotStop('turn_limit'))
        with self.assertRaisesRegex(BotStop,'turn_limit'):self.gate()
        self.b.press.assert_not_called()

    def test_persistent_transition_has_total_deadline_across_passes(self):
        self.f.uid=None;self.b.unit_readiness_wait=(10,100-R.STALL_SECONDS-1)
        with self.assertRaisesRegex(BotStop,'unit_readiness_timeout'):self.gate()
        self.b.snapshot.assert_called_once();self.b.press.assert_not_called()

    def test_stop_is_honored_without_waiting_or_sending_input(self):
        self.b.should_stop.return_value=True
        self.assertEqual(self.gate()[-1],'stop_requested');self.b.sync_game_clock.assert_not_called()

    def test_pending_read_skips_full_burst_and_selection_retry(self):
        self.f.uid=None;self.b.grab=Mock(return_value=self.frame())
        with patch('civbot.time.monotonic',side_effect=lambda:self.now),patch('civbot.time.sleep',side_effect=self.sleep):
            result=self.b.read_unit_selection()
        self.assertEqual(result[-1],'unit_readiness_pending')
        self.b.locate_active.assert_not_called()
        self.b.read_unit_selection=Mock(return_value=result)
        self.b.handle_unit(self.f.info)
        self.b.selection_retry.assert_not_called();self.b.press.assert_not_called()


if __name__=='__main__':unittest.main()
