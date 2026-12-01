import copy
import unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
from PIL import Image
import quick_selection as Q
import unit_registry
import unit_selection
from civbot import Bot,UnitInfo,GameTurnChanged


class QuickSelectionTests(unittest.TestCase):
    def setUp(self):
        self.image=Image.frombytes('RGB',(320,200),bytes((i*31+i//53)%256 for i in range(320*200*3)))
        self.units=[dict(id=i,civ=1,type='Settlers',x=20,y=20,moves=1,
            home=7,veteran=False,busy=False,fortified=False,sentry=False) for i in (1,2)]
        self.city=dict(id=7,owner=1,name='Rome',x=20,y=20)
        self.uid=1;self.tick=10
        self.s=SimpleNamespace(native_turn=10,year=-3800,units=lambda *a:self.units,
            cities=lambda *a:[self.city],selected_unit_id=lambda me:self.uid,
            civ_id=lambda name:1,selection_signature=lambda:bytes([self.uid]))
        self.info=UnitInfo(['Romans','Settlers','Moves: 1','Rome'])
        self.registry=unit_registry.UnitRegistry();self.registry.remember((10,12),self.image)
        self.lease=Q.Lease.create(self.s,1,self.units[0],self.registry,self.image,(10,8),100)
        self.assertIsNotNone(self.lease)

    def verify(self,**kw):
        args=dict(snapshot=self.s,me=1,info=self.info,image=self.image,cities={(10,8)},now=101)
        args.update(kw);return self.lease.verify(**args)

    def test_exact_id_resolves_identical_stacked_units(self):
        self.assertEqual(self.verify(),((10,8),'verified'))
        self.uid=2
        self.assertEqual(self.verify()[1],'selected_unit_changed')

    def test_fresh_position_and_moves_are_used_after_a_move(self):
        self.units[0].update(x=21,moves=2/3)
        self.assertEqual(self.verify(info=UnitInfo(['Romans','Settlers','Moves: 2/3','Rome']))[0],(11,8))

    def test_turn_roster_civilization_and_expiration_invalidate(self):
        self.assertEqual(self.verify(me=2)[1],'civilization_changed')
        self.assertEqual(self.verify(now=111)[1],'expired')
        self.s.native_turn+=1
        self.assertEqual(self.verify()[1],'turn_or_roster_changed')
        self.s.native_turn-=1;self.units.pop()
        self.assertEqual(self.verify()[1],'turn_or_roster_changed')

    def test_wrong_type_moves_home_or_busy_never_reuses_identity(self):
        for field,value in (('type','Catapult'),('home',8),('moves',1/3),('busy',True),('fortified',True)):
            old=self.units[0][field];self.units[0][field]=value
            self.assertIsNone(self.verify()[0],field)
            self.units[0][field]=old
        self.assertIsNone(self.verify(info=UnitInfo(['Romans','Settlers','Moves: ???','Rome']))[0])

    def test_pan_uniform_sea_anchor_conflict_and_out_of_view_rejected(self):
        pan=Image.new('RGB',self.image.size);pan.paste(self.image,(-16,0))
        self.assertEqual(self.verify(image=pan)[1],'viewport_changed')
        self.assertEqual(self.verify(image=Image.new('RGB',(320,200),'blue'))[1],'viewport_changed')
        self.assertEqual(self.verify(cities={(1,1)})[1],'city_anchor_conflict')
        self.units[0]['x']=70
        self.assertEqual(self.verify()[1],'unit_outside_view')

    def frame(self,popup=False):
        return SimpleNamespace(img=self.image,is_map_view=lambda:True,has_popup=lambda:popup,
            panel_lines=lambda:self.info.lines,is_city_tile=lambda c,r:(c,r)==(10,8))

    def bot(self):
        b=Bot.__new__(Bot);b.quick_selection_enabled=True;b.selection_lease=self.lease
        b.turns_seen={1};b.recorder=Mock();b.snap=Mock(return_value=self.s)
        b.my_civ=Mock(return_value=1);b.grab=Mock(return_value=self.frame());b.press=Mock()
        b.locate_active=Mock(return_value=([self.frame()],(10,8),{(10,8)}))
        return b

    def test_success_skips_blink_burst_and_sends_no_keys(self):
        b=self.bot()
        with patch('civbot.time.monotonic',return_value=101),patch('civbot.time.sleep'):
            result=b.read_unit_selection()
        self.assertIsNone(result[-1]);self.assertEqual(result[2],(10,8))
        b.locate_active.assert_not_called();b.press.assert_not_called()
        self.assertEqual(b.identity_marker['unit_id'],1)

    def test_changed_selection_falls_back_to_full_burst(self):
        b=self.bot();self.uid=2
        with patch('civbot.time.monotonic',return_value=101),patch('civbot.time.sleep'):
            b.read_unit_selection()
        b.locate_active.assert_called_once();self.assertIsNone(b.selection_lease)
        b.press.assert_not_called()

    def test_long_observation_is_discarded_even_when_screen_and_memory_match(self):
        b=self.bot();b.quick_selection_enabled=False
        with patch('civbot.time.monotonic',side_effect=[100, 110.01]):
            with self.assertRaises(GameTurnChanged):
                b.read_unit_selection()
        self.assertIsNone(b.selection_lease)
        self.assertIsNone(b.identity_verified_selection)
        b.press.assert_not_called()
        self.assertEqual(b.recorder.event.call_args.args[0],'selection_observation_expired')

    def test_normal_full_observation_still_resolves(self):
        b=self.bot();b.quick_selection_enabled=False
        with patch('civbot.time.monotonic',side_effect=[100, 101]):
            result=b.read_unit_selection()
        self.assertIsNone(result[-1]);self.assertEqual(result[2],(10,8))
        b.press.assert_not_called()

    def test_dialog_or_midcheck_memory_change_invalidates_without_order(self):
        for popup in (False,True):
            b=self.bot();b.grab=Mock(return_value=self.frame(popup))
            sig=unit_selection.memory_signature(self.s,1)
            if not popup:
                altered=copy.copy(self.s);altered.selection_signature=lambda:b'changed'
                b.snap=Mock(return_value=altered)
            with patch('civbot.time.monotonic',return_value=101),patch('civbot.time.sleep'):
                result=b.try_quick_selection(self.frame(),self.info,self.s,1,sig)
            self.assertIsNone(result);self.assertIsNone(b.selection_lease);b.press.assert_not_called()

    def test_immediate_input_guard_rejects_identical_stack_selection_change(self):
        b=self.bot();b.hwnd=123;b.game_clock=type('Clock',(),{'current':10,'__len__':lambda s:1})()
        b.sync_game_clock=Mock(return_value=self.s)
        b.quick_input_unit=(1,1,self.lease.state)
        self.uid=2
        with self.assertRaises(GameTurnChanged):b.guard_game_input(123)
        self.assertIsNone(b.selection_lease);b.press.assert_not_called()

    def test_immediate_input_guard_accepts_exact_identity(self):
        b=self.bot();b.hwnd=123;b.game_clock=SimpleNamespace(current=10)
        b.sync_game_clock=Mock(return_value=self.s);b.quick_input_unit=(1,1,self.lease.state)
        b.guard_game_input(123)
        self.assertIs(b.selection_lease,self.lease)


if __name__=='__main__':unittest.main()
