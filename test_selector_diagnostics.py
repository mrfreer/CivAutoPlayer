import unittest
import gamestate
import test_memory_selection as fixtures


class SelectorDiagnosticsTests(unittest.TestCase):
    def test_verified_and_each_rejection_preserve_original_decoding(self):
        f=fixtures.MemorySelectionTests()
        cases=[(1,7,7,1,'verified'),(1,7,8,1,'selectors_disagree'),
            (2,7,7,1,'different_civilization_selected'),(1,-1,-1,1,'invalid_unit_slot'),
            (1,128,128,1,'invalid_unit_slot'),(0,7,7,0,'invalid_expected_civilization'),
            (-3988,879,6,1,'invalid_selector_owner'),(2992,1444,23,1,'invalid_selector_owner')]
        for owner,slot,cursor,me,reason in cases:
            s=f.snapshot(owner,slot,cursor);before=s.raw;decoded=s.selected_unit_id(me)
            d=s.selection_diagnostics(me)
            self.assertEqual(d['reason'],reason)
            self.assertEqual((d['owner'],d['displayed'],d['cursor']),(owner,slot,cursor))
            self.assertEqual(d['selected_unit_id'],decoded)
            self.assertEqual(s.raw,before)

    def test_unknown_layout_reports_raw_values_without_trusting_them(self):
        s=fixtures.MemorySelectionTests().snapshot(1,7,7);raw=bytearray(s.raw)
        raw[gamestate.LAYOUT['unit_types'][0]-gamestate.SPAN_LO]^=1
        s=gamestate.Snapshot(bytes(raw));d=s.selection_diagnostics(1)
        self.assertEqual(d['reason'],'unsupported_layout')
        self.assertFalse(d['layout_verified']);self.assertIsNone(d['selected_unit_id'])
        self.assertEqual(d['displayed'],7)


if __name__=='__main__':unittest.main()
