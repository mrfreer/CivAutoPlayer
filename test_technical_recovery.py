import unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
from civbot import Bot,UnitInfo
from test_menus import screen
import city_security,notice_recovery,unit_selection


class TechnicalRecoveryTests(unittest.TestCase):
    def test_three_actual_idle_failures_are_closed_popups(self):
        for name in ('idle_temple_rome','idle_temple_carthage','idle_civil_war'):
            f=screen(name)
            self.assertTrue(f.is_map_view());self.assertTrue(f.has_popup())
        self.assertFalse(screen('enter_guard_ocean_map').has_popup())

    def test_zero_gold_native_quote_is_unaffordable_not_unreadable(self):
        f=screen('defender_buy_unaffordable')
        q=city_security.buy_quote(f)
        self.assertEqual((q['unit'],q['cost'],q['treasury'],q['items']),('Phalanx',31,0,[]))
        self.assertIsNone(city_security.buy_menu(f))
        f.img.paste((0,0,0),(102,101,199,109))
        self.assertIsNone(city_security.buy_quote(f))

    def test_spaceship_waits_before_one_alternate_ack_and_stays_bounded(self):
        a=notice_recovery.Announcement('Germans',0)
        self.assertEqual([a.action('Germans',t) for t in (0,1,3,4,6,11,12)],
                         ['space','wait','wait','enter','wait','wait','stop'])
        self.assertEqual(a.action('Mongols',13),'space')

    def test_no_repeated_space_spam_on_same_ship_notice(self):
        b=Bot.__new__(Bot);b.press=Mock();b.wait_change=Mock()
        with patch('civbot.time.monotonic',side_effect=[0,1,2,4]),patch('civbot.time.sleep'):
            for _ in range(4):self.assertTrue(b.handle_continue(screen('repeated_spaceship_announcement')))
        self.assertEqual([c.args[0] for c in b.press.call_args_list],['space','enter'])

    def selected(self,uid=7):
        units=[dict(id=7,civ=1,type='Settlers',x=11,y=11,moves=1,home=1,busy=False,fortified=False,sentry=False)]
        cities=[dict(id=1,name='Rome',x=10,y=10),dict(id=2,name='Paris',x=14,y=13)]
        return SimpleNamespace(selected_unit_id=lambda me:uid,units=lambda me:units,cities=lambda:cities)

    def test_missing_blink_can_use_two_unique_city_anchors_and_selected_slot(self):
        info=UnitInfo(['Roman','Settlers','Moves: 1','Rome'])
        s=self.selected()
        self.assertEqual(unit_selection.anchored_selected_position(s,1,info,{(2,2),(6,5)}),(3,3))
        self.assertIsNone(unit_selection.anchored_selected_position(s,1,info,{(2,2)}))
        self.assertIsNone(unit_selection.anchored_selected_position(self.selected(None),1,info,{(2,2),(6,5)}))
        self.assertIsNone(unit_selection.anchored_selected_position(self.selected(99),1,info,{(2,2),(6,5)}))

    def test_ambiguous_city_layout_does_not_invent_unit_position(self):
        s=self.selected();s.cities=lambda:[dict(id=i,name='Rome',x=x,y=y) for i,(x,y) in enumerate(((10,10),(14,13),(30,10),(34,13)))]
        self.assertIsNone(unit_selection.anchored_selected_position(s,1,UnitInfo(['Roman','Settlers','Moves: 1','Rome']),{(2,2),(6,5)}))

    def test_bad_quote_retries_back_off_instead_of_visiting_every_turn(self):
        s=city_security.Security();c=dict(id=1,x=2,y=3)
        self.assertEqual(s.buy_failed(c,10),12)
        self.assertFalse(s.buy_ready(c,11));self.assertTrue(s.buy_ready(c,12))
        self.assertEqual(s.buy_failed(c,12),16)

    def test_popup_during_unit_burst_defers_to_next_ui_step_without_order(self):
        b=Bot.__new__(Bot);b.identity_frames=[screen('idle_temple_rome')]
        b.identity_unstable_since=-100;b.press=Mock();b.repeat=0
        info=UnitInfo(['Roman','Phalanx','Moves: 1','Rome'])
        b.read_unit_selection=Mock(return_value=(info,[],None,set(),None,None,'selection_changed'))
        b.handle_unit(info)
        self.assertFalse(hasattr(b,'identity_unstable_since'));b.press.assert_not_called()

    def test_completed_unit_selection_transition_reacquires_without_false_timeout(self):
        old=UnitInfo(['Roman','Phalanx','Moves: 0','Caesarea'])
        new=UnitInfo(['Roman','Cavalry','Moves: 2','Caesarea'])
        frame=Mock();frame.is_map_view.return_value=True;frame.has_popup.return_value=False
        frame.panel_lines.return_value=new.lines
        b=Bot.__new__(Bot);b.identity_frames=[frame]*3;b.identity_unstable_since=-100;b.press=Mock()
        b.read_unit_selection=Mock(return_value=(old,[],None,set(),None,None,'selection_changed'))
        b.handle_unit(old)
        self.assertFalse(hasattr(b,'identity_unstable_since'));b.press.assert_not_called()


if __name__=='__main__':unittest.main()
