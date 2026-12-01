import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from PIL import Image
from civbot import Bot,Frame,UnitInfo,BotStop
import unit_selection
from fractions import Fraction


class SelectionTests(unittest.TestCase):
    def test_road_submoves_are_thirds_not_decimal_tenths(self):
        for text,value in [('0.1',Fraction(1,3)),('0.2',Fraction(2,3)),('1.2',Fraction(5,3)),('2/3',Fraction(2,3)),('1',Fraction(1))]:
            self.assertEqual(unit_selection.movement_value(text),value)
        self.assertTrue(unit_selection.exhausted(self.info('0.0')))
        self.assertFalse(unit_selection.exhausted(self.info('0.2')))
        for text in ('0.8','?','1/0',None):
            self.assertIsNone(unit_selection.movement_value(text))

    def info(self,moves='1'):
        return UnitInfo(['Roman','Settlers','Moves: '+moves,'Carthage','(Plains)','','',''])

    def frames(self):
        image=Image.open(Path(__file__).parent/'tests/fixtures/unit_identity_1991.png').convert('RGB').resize((320,200),0)
        return [Frame(image.copy()) for _ in range(6)]

    def test_saved_static_frame_does_not_invent_a_blink(self):
        pos,trace=unit_selection.marker([f.img for f in self.frames()])
        self.assertIsNone(pos)
        self.assertEqual(trace['reason'],'marker_missing')

    def test_controlled_blink_on_saved_map_is_localized(self):
        frames=self.frames()
        for f in frames[3:]:f.img.paste('black',(272,88,288,104))
        self.assertEqual(unit_selection.marker([f.img for f in frames])[0],(12,5))
        self.assertTrue(unit_selection.view_stable([f.img for f in frames]))

    def test_equal_animation_is_ambiguous_instead_of_arbitrary_first_tile(self):
        a=Image.new('RGB',(320,200),'black');b=a.copy()
        b.paste('white',(80,8,96,24));b.paste('white',(96,8,112,24))
        pos,trace=unit_selection.marker([a,b])
        self.assertIsNone(pos);self.assertEqual(trace['reason'],'marker_ambiguous')

    def test_real_map_pan_rejected_even_if_panel_stays_identical(self):
        a=self.frames()[0].img;b=a.copy();b.paste(a.crop((96,8,320,200)),(80,8))
        self.assertFalse(unit_selection.view_stable([a,b]))

    def bot(self):
        b=Bot.__new__(Bot);b.treaty_block=False;b.turns_seen={1};b.last_year='1991'
        b.press=Mock();b.save_identity_evidence=Mock();b.military_plan=Mock();b.settler_plan=Mock()
        b.snapshot=Mock()
        return b

    def test_changed_selection_sends_no_order_and_times_out_bounded(self):
        b=self.bot();b.identity_frames=[]
        b.read_unit_selection=Mock(return_value=(self.info(),[],None,set(),None,None,'selection_changed'))
        b.handle_unit(self.info());b.press.assert_not_called()
        b.identity_acquisition_since=-100
        with self.assertRaisesRegex(BotStop,'unit_selection_unstable'):b.handle_unit(self.info())
        b.press.assert_not_called()

    def test_zero_move_panel_advances_selection_without_military_planning(self):
        b=self.bot();b.identity_frames=[]
        b.read_unit_selection=Mock(return_value=(self.info('0'),[],(1,1),set(),None,None,None))
        for _ in range(3):b.handle_unit(self.info())
        with self.assertRaisesRegex(BotStop,'exhausted_selection_stalled'):b.handle_unit(self.info())
        self.assertEqual(b.press.call_count,3)
        b.military_plan.assert_not_called();b.settler_plan.assert_not_called()

    def selection_bot(self,changed_panel=False,changed_memory=False):
        b=self.bot();frames=self.frames()
        for f in frames:
            f.panel_lines=Mock(return_value=self.info().lines)
            f.is_map_view=Mock(return_value=True);f.has_popup=Mock(return_value=False)
        after=self.frames()[0]
        after.panel_lines=Mock(return_value=self.info('0' if changed_panel else '1').lines)
        after.is_map_view=Mock(return_value=True);after.has_popup=Mock(return_value=False)
        b.grab=Mock(side_effect=[frames[0],after])
        b.locate_active=Mock(return_value=(frames,(12,5),set()))
        def state(x):return SimpleNamespace(year=1991,units=lambda *a:[dict(id=1,x=x)],cities=lambda:[])
        b.snap=Mock(side_effect=[state(1),state(2 if changed_memory else 1)])
        b.my_civ=Mock(return_value=1)
        return b

    def test_bracket_rejects_changed_panel(self):
        self.assertEqual(self.selection_bot(changed_panel=True).read_unit_selection()[-1],'selection_changed')

    def test_bracket_rejects_memory_changed_during_screen_capture(self):
        self.assertEqual(self.selection_bot(changed_memory=True).read_unit_selection()[-1],'memory_changed')

    def test_bracket_accepts_consistent_panel_and_memory(self):
        self.assertIsNone(self.selection_bot().read_unit_selection()[-1])

    def test_missing_blink_gets_one_extended_sample(self):
        b=self.bot();b.frames=Mock(side_effect=[self.frames(),self.frames()])
        frames,pos,_=b.locate_active()
        self.assertEqual(len(frames),12);self.assertIsNone(pos)
        self.assertEqual(b.frames.call_count,2)

    def test_evidence_preserves_burst_before_recovery_and_has_storage_cap(self):
        import json
        b=Bot.__new__(Bot);b.turns_seen={1};b.recorder=None
        frames=self.frames()
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent/'build') as tmp,patch('civbot.LOG_DIR',tmp):
            b.save_identity_evidence('marker_missing',frames)
            path=Path(tmp)/'identity-00-marker_missing'
            self.assertEqual(len(list(path.glob('frame-*.png'))),6)
            data=json.loads((path/'selection.json').read_text())
            self.assertEqual(data['reason'],'marker_missing');self.assertEqual(len(data['panels']),6)
            b.identity_evidence_count=8
            b.save_identity_evidence('another_failure',frames)
            self.assertEqual(len(list(Path(tmp).iterdir())),1)


if __name__=='__main__':unittest.main()
