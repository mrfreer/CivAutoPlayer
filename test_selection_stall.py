import unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
from civbot import Bot,UnitInfo,BotStop

class SelectionStallTests(unittest.TestCase):
    def bot(self):
        b=Bot.__new__(Bot);b.turns_seen={1};b.last_year='2080 BC';b.treaty_block=False
        info=UnitInfo(['Roman','Militia','Moves: 1','Caesarea','(River)','','',''])
        frame=SimpleNamespace(panel_lines=lambda:info.lines,is_map_view=lambda:True,has_popup=lambda:False)
        unit=dict(civ=1,id=2,type='Militia',moves=1,x=54,y=29,home=12)
        state=SimpleNamespace(units=lambda *a:[unit],cities=lambda *a:[dict(id=12,name='Caesarea')],
            selected_unit_id=lambda me:2,selection_signature=lambda:b'stable',civ_id=lambda name:1)
        b.identity_frames=[frame];b.grab=Mock(return_value=frame);b.snap=Mock(return_value=state)
        b.press=Mock();b.save_identity_evidence=Mock();b.save_recent_frames=Mock();b.recorder=Mock()
        b.separate_unidentified_stack=Mock(return_value=False);b.last_sig=None;b.repeat=0
        return b,info,state

    def test_alternating_capture_and_location_failures_share_one_deadline(self):
        b,i,s=self.bot()
        with patch('civbot.time.monotonic',return_value=0):
            b.read_unit_selection=Mock(return_value=(i,[],None,set(),s,1,None));b.handle_unit(i)
        with patch('civbot.time.monotonic',return_value=10):
            b.read_unit_selection.return_value=(i,[],None,set(),s,1,'memory_changed');b.handle_unit(i)
        with patch('civbot.time.monotonic',return_value=16):
            b.read_unit_selection.return_value=(i,[],None,set(),s,1,None);b.handle_unit(i)
        b.press.assert_called_once_with('w')
        with patch('civbot.time.monotonic',return_value=31):
            b.read_unit_selection.return_value=(i,[],None,set(),s,1,'memory_changed')
            with self.assertRaisesRegex(BotStop,'unit_selection_unstable'):b.handle_unit(i)
        b.press.assert_called_once_with('w')

    def test_wait_requires_matching_panel_roster_and_stable_selector(self):
        for conflict in ('popup','selector','home','civ','fortified'):
            with self.subTest(conflict=conflict):
                b,i,s=self.bot();b.identity_unstable_since=0
                if conflict=='popup':b.grab.return_value.has_popup=lambda:True
                if conflict=='selector':b.snap.return_value=SimpleNamespace(**dict(vars(s),selection_signature=lambda:b'other'))
                if conflict=='home':s.units=lambda *a:[dict(civ=1,id=2,type='Militia',moves=1,x=54,y=29,home=0)]
                if conflict=='civ':s.civ_id=lambda name:2
                if conflict=='fortified':s.units=lambda *a:[dict(civ=1,id=2,type='Militia',moves=1,x=54,y=29,home=12,fortified=True)]
                with patch('civbot.time.monotonic',return_value=16):
                    with self.assertRaises(BotStop):b.selection_retry('no_anchor_match',i,s,1)
                b.press.assert_not_called()

    def test_repeated_stable_tail_does_not_restart_the_acquisition_deadline(self):
        b,i,s=self.bot();old=UnitInfo(['Roman','Phalanx','Moves: 0','Rome'])
        b.identity_frames=[b.grab.return_value]*3
        b.read_unit_selection=Mock(return_value=(old,[],None,set(),s,1,'selection_changed'))
        with patch('civbot.time.monotonic',return_value=0):b.handle_unit(old)
        self.assertEqual(b.identity_acquisition_since,0)
        with patch('civbot.time.monotonic',return_value=16):
            with self.assertRaises(BotStop):b.handle_unit(old)
        b.press.assert_not_called()

    def test_resolved_unit_clears_the_acquisition_deadline(self):
        b,i,s=self.bot();b.identity_unstable_since=0;b.identity_wait_attempted=True;b.identity_wait_sent=True
        b.selection_acquired()
        self.assertFalse(hasattr(b,'identity_unstable_since'))
        self.assertFalse(hasattr(b,'identity_wait_sent'))
        b.recorder.event.assert_called_once_with('unit_selection_recovered',turn=1)

if __name__=='__main__':unittest.main()
