import unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
from civbot import Bot,UnitInfo,BotStop
import movement


class UnitIdentityTests(unittest.TestCase):
    def unit(self,uid=3,**changes):
        return dict(dict(id=uid,civ=1,x=10,y=10,type='Catapult',attack=6,moves=1,
                         busy=False,fortified=False,sentry=False),**changes)

    def state(self,units,cities=None):
        return SimpleNamespace(units=lambda *a:units,cities=lambda:cities or [dict(x=10,y=10)])

    def test_single_memory_candidate_still_has_to_match_visible_city_anchors(self):
        b=Bot.__new__(Bot);u=self.unit()
        s=self.state([u],[dict(x=50,y=30)])
        self.assertIsNone(b.active_map_pos(s,1,'Catapult',(1,1),{(1,1)}))
        self.assertEqual(b.active_map_pos(self.state([u]),1,'Catapult',(1,1),{(1,1)}),u)

    def test_equal_campaign_attackers_share_a_move_without_claiming_an_exact_id(self):
        b=Bot.__new__(Bot);units=[self.unit(i) for i in (3,4)]
        b.campaign=SimpleNamespace(members={i:dict(role='attacker') for i in (3,4)})
        self.assertEqual(b.active_map_pos(self.state(units),1,'Catapult',(1,1),{(1,1)})['id'],3)
        self.assertEqual(set(b.active_stack_candidates),{3,4})
        units[1]['attack']=8
        self.assertIsNone(b.active_map_pos(self.state(units),1,'Catapult',(1,1),{(1,1)}))
        units[1]['attack']=6;b.campaign.members.pop(4)
        self.assertIsNone(b.active_map_pos(self.state(units),1,'Catapult',(1,1),{(1,1)}))

    def frame(self,info):
        f=Mock();f.is_map_view.return_value=True;f.has_popup.return_value=False
        f.panel_lines.return_value=info.lines
        return f

    def test_first_fortify_command_cannot_spill_into_a_changed_unit_panel(self):
        b=Bot.__new__(Bot);info=UnitInfo(['Romans','Phalanx','Moves: 1','Rome'])
        changed=UnitInfo(['Romans','Catapult','Moves: 1','Rome'])
        b.grab=Mock(side_effect=[self.frame(info),self.frame(changed)])
        b.press=Mock()
        self.assertTrue(b.act(info,['f']))
        b.press.assert_not_called()

    def test_actual_stack_mover_is_resolved_before_rejecting_the_move(self):
        b=Bot.__new__(Bot);info=UnitInfo(['Romans','Catapult','Moves: 1','Rome'])
        frame=self.frame(info);b.grab=Mock(return_value=frame)
        states={i:(10,10,1,1,'Catapult') for i in (3,4)}
        b.active_stack_candidates=dict(states);b.moving_unit_id=3
        b.movement_state=Mock(side_effect=lambda uid:states[uid])
        b.press=Mock(side_effect=lambda key:states.update({4:(11,10,0,1,'Catapult')}))
        b.turns_seen={1};b.recorder=Mock();b.no_progress=movement.NoProgress()
        b.rejected_moves=movement.RejectedMoves()
        with patch('civbot.time.sleep'):
            self.assertTrue(b.act(info,['kp6']))
        self.assertEqual(b.moving_unit_id,4)
        self.assertFalse(b.rejected_moves.failures)
        self.assertEqual(b.recorder.event.call_args.kwargs['unit_id'],4)

    def test_unidentified_unit_cannot_fall_through_to_fortify(self):
        b=Bot.__new__(Bot);info=UnitInfo(['Romans','Catapult','Moves: 1','Rome'])
        frame=self.frame(info)
        b.treaty_block=False;b.last_year='1 AD'
        b.locate_active=Mock(return_value=([frame],(1,1),{(1,1)}))
        b.snap=Mock(return_value=object());b.my_civ=Mock(return_value=1)
        b.active_map_pos=Mock(return_value=None);b.grab=Mock(return_value=frame)
        b.read_unit_selection=Mock(return_value=(info,[frame],(1,1),{(1,1)},object(),1,None))
        b.identity_frames=[frame];b.save_identity_evidence=Mock()
        b.press=Mock();b.snapshot=Mock();b.military_plan=Mock(return_value=['f'])
        for _ in range(4):b.handle_unit(info)
        b.press.assert_not_called();b.military_plan.assert_not_called()
        b.handle_unit(info);b.press.assert_called_once_with('space')
        with self.assertRaises(BotStop):b.handle_unit(info)
