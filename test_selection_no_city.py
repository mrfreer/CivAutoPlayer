"""Replay the two November 11 terminal selection captures without game input."""
import json
from pathlib import Path
import unittest
from unittest.mock import Mock
from PIL import Image
from civbot import Bot, Frame
import gamestate


class NoCitySelectionTests(unittest.TestCase):
    def replay(self, number, change=None):
        folder=Path(__file__).parent/'tests/fixtures/selection_no_city'/f'map-{number}'
        data=json.loads((folder/'selection.json').read_text())
        frames=[Frame(Image.open(p).convert('RGB')) for p in sorted(folder.glob('frame-*.png'))]
        state=gamestate.Snapshot((folder/'snapshot.bin').read_bytes())
        b=Bot.__new__(Bot)
        b.grab=Mock(side_effect=[frames[0],frames[-1]])
        b.snap=Mock(return_value=state)
        b.my_civ=Mock(return_value=data['civ'])
        b.frames=Mock(return_value=frames[1:-1])
        b.record_memory_identity=Mock()
        if change=='static': b.frames.return_value=[frames[1]]*6
        if change=='memory':
            from types import SimpleNamespace
            other=SimpleNamespace(units=state.units,cities=state.cities,
                year=state.year,selection_signature=lambda:b'changed')
            b.snap.side_effect=[other,state]
        info,_,pos,cities,s,me,error=b.read_unit_selection()
        b.identity_panel=info
        return b,info,pos,cities,s,me,error,data

    def test_recorded_failures_resolve_exact_selected_slot_without_city(self):
        for number in (1,2):
            with self.subTest(map=number):
                b,i,pos,cities,s,me,error,data=self.replay(number)
                self.assertIsNone(error)
                self.assertFalse(cities)
                evidence=b.identity_verified_selection
                b.identity_verified_selection=None
                self.assertIsNone(b.active_map_pos(s,me,i.type,pos,cities))
                self.assertEqual(b.identity_matching['reason'],'memory_selection_needs_map_anchor')
                b.identity_verified_selection=evidence
                self.assertEqual(b.active_map_pos(s,me,i.type,pos,cities)['id'],data['selected_unit_id'])
                self.assertEqual(b.identity_matching['reason'],'memory_selection_verified_blink')

    def test_missing_blink_or_changing_memory_cannot_authorize_selection(self):
        for change in ('static','memory'):
            b,i,pos,cities,s,me,error,_=self.replay(1,change)
            self.assertIsNone(b.identity_verified_selection)
            if change=='memory': self.assertEqual(error,'memory_changed')

    def test_old_evidence_cannot_authorize_different_position(self):
        b,i,pos,cities,s,me,error,_=self.replay(1)
        self.assertIsNone(b.active_map_pos(s,me,i.type,(0,0),cities))


if __name__=='__main__': unittest.main()
