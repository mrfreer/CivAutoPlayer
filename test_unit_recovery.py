import unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
import movement
from civbot import Bot,BotStop,UnitInfo


class UnitRecoveryTests(unittest.TestCase):
    def unit(self,**changes):
        return dict(dict(id=7,civ=1,type='Settlers',x=10,y=10,moves=1,
                         busy=False,fortified=False,sentry=False),**changes)

    def setup_bot(self,unit=None):
        unit=unit or self.unit();b=Bot.__new__(Bot)
        info=UnitInfo(['Romans',unit['type'],'Moves: 1','Rome','(Plains)'])
        frame=Mock();frame.is_map_view.return_value=True;frame.has_popup.return_value=False
        frame.panel_lines.return_value=info.lines
        snapshot=SimpleNamespace(year=-1000,units=lambda me:[dict(unit)])
        b.snap=Mock(return_value=snapshot);b.my_civ=Mock(return_value=1)
        b.grab=Mock(return_value=frame);b.active_map_pos=Mock(return_value=unit)
        b.press=Mock();b.snapshot=Mock();b.recorder=Mock();b.turns_seen={1}
        b.site_targets={7:(20,20),8:(30,30)};b.worker_jobs={7:((11,10),'road')}
        b.road_jobs={7:((11,10),())};b.worker_ids={7};b.reinforce={7:'Rome'}
        guard=movement.NoProgress()
        for _ in range(4):guard.observe(unit,1)
        return b,unit,info,guard

    def test_per_unit_guard_survives_alternating_units_but_resets_on_real_progress(self):
        guard=movement.NoProgress();a=self.unit();b=self.unit(id=8)
        for _ in range(3):
            self.assertFalse(guard.observe(a,1));self.assertFalse(guard.observe(b,1))
        self.assertTrue(guard.observe(a,1))
        for changed in (dict(x=11),dict(moves=.666),dict(sentry=True)):
            self.assertFalse(guard.observe(dict(a,**changed),1))
        self.assertFalse(guard.observe(a,2))
        self.assertFalse(guard.observe(dict(a,civ=2),1))

    def test_military_fortifies_and_clears_only_its_own_assignments(self):
        b,u,info,g=self.setup_bot(self.unit(type='Phalanx'))
        b.press.side_effect=lambda key:u.update(fortified=True)
        with patch('civbot.time.sleep'):b.recover_unit(info,u,(1,1),set(),g)
        b.press.assert_called_once_with('f')
        self.assertEqual(b.site_targets,{8:(30,30)})
        self.assertFalse(b.worker_jobs);self.assertFalse(b.road_jobs);self.assertFalse(b.worker_ids)
        self.assertTrue(b.recorder.event.call_args.kwargs['verified'])

    def test_settler_sentries_without_building_a_fortress_or_disbanding(self):
        b,u,info,g=self.setup_bot()
        b.press.side_effect=lambda key:u.update(sentry=True)
        with patch('civbot.time.sleep'):b.recover_unit(info,u,(1,1),set(),g)
        b.press.assert_called_once_with('s')
        self.assertEqual(b.recorder.event.call_args.kwargs['action'],'sentry')

    def test_animation_only_recovery_is_bounded_and_no_orders_is_verified(self):
        b,u,info,g=self.setup_bot()
        b.wait_change=Mock(return_value=True)
        def press(key):
            if key=='space':u['moves']=0
        b.press.side_effect=press
        with patch('civbot.time.sleep'):b.recover_unit(info,u,(1,1),set(),g)
        self.assertEqual([c.args[0] for c in b.press.call_args_list],['s','space'])
        self.assertEqual([c.kwargs['verified'] for c in b.recorder.event.call_args_list],[False,True])
        b.wait_change.assert_not_called()

    def test_unresponsive_recovery_stops_instead_of_repeating_keys(self):
        b,u,info,g=self.setup_bot()
        with patch('civbot.time.sleep'):
            for _ in range(2):
                with self.assertRaises(BotStop) as stopped:b.recover_unit(info,u,(1,1),set(),g)
                self.assertEqual(stopped.exception.reason,'unit_recovery_failed')
        self.assertEqual([c.args[0] for c in b.press.call_args_list],['s','space'])

    def test_selection_change_and_popups_receive_no_recovery_keys(self):
        for case in ('popup','unit'):
            b,u,info,g=self.setup_bot()
            if case=='popup':b.grab.return_value.has_popup.return_value=True
            else:b.active_map_pos.return_value=self.unit(id=8)
            b.recover_unit(info,u,(1,1),set(),g)
            b.press.assert_not_called()
            self.assertFalse(g.attempted(u,'s'))


if __name__=='__main__':unittest.main()
