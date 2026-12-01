import json,struct,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
import gamestate,unit_selection
from civbot import Bot,UnitInfo


class MemorySelectionTests(unittest.TestCase):
    def snapshot(self,owner=None,slot=None,cursor=None):
        f=json.loads((Path(__file__).parent/'tests/fixtures/memory_selection_profile.json').read_text())
        raw=bytearray(gamestate.SPAN_HI-gamestate.SPAN_LO)
        for name in ('unit_types','tech_table','selected_civ_and_unit','selected_unit_cursor'):
            off,size=gamestate.LAYOUT[name];raw[off-gamestate.SPAN_LO:off-gamestate.SPAN_LO+size]=bytes.fromhex(f[name])
        owner=f['expected_civ'] if owner is None else owner
        slot=f['expected_unit_id'] if slot is None else slot
        cursor=slot if cursor is None else cursor
        off=gamestate.LAYOUT['selected_civ_and_unit'][0]-gamestate.SPAN_LO
        struct.pack_into('<hh',raw,off,owner,slot)
        struct.pack_into('<h',raw,gamestate.LAYOUT['selected_unit_cursor'][0]-gamestate.SPAN_LO,cursor)
        return gamestate.Snapshot(bytes(raw))

    def test_real_game_profile_and_consistent_selectors_decode(self):
        self.assertEqual(self.snapshot(owner=2,slot=19).selected_unit_id(2),19)
        self.assertEqual(self.snapshot(owner=1,slot=7).selected_unit_id(1),7)

    def test_disagreement_wrong_civ_and_invalid_slots_are_not_ids(self):
        for owner,slot,cursor,me in [(2,19,20,2),(1,7,7,2),(2,128,128,2),(2,-1,-1,2),(0,7,7,0)]:
            self.assertIsNone(self.snapshot(owner,slot,cursor).selected_unit_id(me))

    def test_unrecognized_game_tables_disable_memory_selectors(self):
        s=self.snapshot();raw=bytearray(s.raw)
        raw[gamestate.LAYOUT['unit_types'][0]-gamestate.SPAN_LO]^=1
        self.assertIsNone(gamestate.Snapshot(bytes(raw)).selected_unit_id(2))

    def test_selection_changes_are_progress_even_when_units_do_not_move(self):
        def state(signature):
            return SimpleNamespace(year=100,units=lambda me:[],cities=lambda:[],selection_signature=lambda:signature)
        self.assertNotEqual(unit_selection.memory_signature(state(b'one'),1),unit_selection.memory_signature(state(b'two'),1))

    def roster(self,slot=42,home=1,busy=False):
        units=[dict(civ=1,id=i,type='Catapult',x=10,y=10,moves=1,home=1,busy=False,fortified=False,sentry=False,attack=6) for i in (41,42)]
        units[1].update(home=home,busy=busy)
        return SimpleNamespace(units=lambda *a:units,cities=lambda *a:[dict(id=1,name='Rome',x=10,y=10)],
            selected_unit_id=lambda me:slot,civ_id=lambda name:1)

    def bot(self):
        b=Bot.__new__(Bot);b.identity_panel=UnitInfo(['Roman','Catapult','Moves: 1','Rome'])
        return b

    def test_identical_stack_uses_selected_id_instead_of_lowest_id(self):
        b=self.bot()
        self.assertEqual(b.active_map_pos(self.roster(),1,'Catapult',(1,1),{(1,1)})['id'],42)
        self.assertEqual(b.identity_matching['reason'],'memory_selection_anchor_match')
        self.assertEqual(b.active_stack_candidates,{})

    def test_memory_does_not_override_home_activity_or_roster_conflicts(self):
        for state in (self.roster(99),self.roster(home=2),self.roster(busy=True)):
            b=self.bot();self.assertIsNone(b.active_map_pos(state,1,'Catapult',(1,1),{(1,1)}))
            self.assertEqual(b.identity_matching['reason'],'memory_selection_roster_conflict')

    def test_memory_cannot_invent_a_map_anchor_for_ambiguous_stack(self):
        state=self.roster();state.units()[1]['x']=12
        b=self.bot();self.assertIsNone(b.active_map_pos(state,1,'Catapult',(1,1),set()))
        self.assertEqual(b.identity_matching['reason'],'memory_selection_needs_map_anchor')
        self.assertIsNone(b.active_map_pos(self.roster(),1,'Catapult',(1,1),{(2,2)}))

    def test_same_tile_stack_needs_no_city_label_to_distinguish_slots(self):
        b=self.bot();self.assertEqual(b.active_map_pos(self.roster(),1,'Catapult',(1,1),set())['id'],42)
        self.assertEqual(b.identity_matching['reason'],'memory_selection_stack')

    def test_memory_resolution_is_recorded_once_per_unit_per_turn(self):
        b=self.bot();b.recorder=Mock();b.turns_seen={1}
        for _ in range(2):b.active_map_pos(self.roster(),1,'Catapult',(1,1),{(1,1)})
        self.assertEqual(b.recorder.event.call_count,1)
        self.assertEqual(b.recorder.event.call_args.args[0],'unit_identity_resolved')
        b.turns_seen.add(2);b.active_map_pos(self.roster(),1,'Catapult',(1,1),{(1,1)})
        self.assertEqual(b.recorder.event.call_count,2)

    def test_changed_id_with_identical_panel_sends_no_stale_order(self):
        b=self.bot();b.moving_unit_id=41;b.recorder=Mock();b.turns_seen={1};b.press=Mock()
        frame=Mock();frame.is_map_view.return_value=True;frame.has_popup.return_value=False
        frame.panel_lines.return_value=b.identity_panel.lines;b.grab=Mock(return_value=frame)
        state=self.roster();state.selection_signature=lambda:b'known'
        b.snap=Mock(return_value=state);b.my_civ=Mock(return_value=1)
        self.assertTrue(b.act(b.identity_panel,['kp6']))
        b.press.assert_not_called()
        self.assertEqual(b.recorder.event.call_args.args[0],'selection_changed_before_order')


if __name__=='__main__':unittest.main()
