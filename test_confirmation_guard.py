from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
import json,tempfile,unittest
from PIL import Image
import confirmation_guard as cg
from civbot import Bot,Frame,BotStop
from test_menus import screen
import winio


class ConfirmationGuardTests(unittest.TestCase):
    def setUp(self):
        ready=patch('civbot.winio.ready',return_value=True)
        ready.start();self.addCleanup(ready.stop)

    def test_third_enter_in_same_context_is_blocked(self):
        g=cg.Guard()
        self.assertTrue(g.allow(['end_turn'],'a'));self.assertTrue(g.allow(['end_turn'],'a'))
        self.assertFalse(g.allow(['end_turn'],'a'))

    def test_known_new_dialog_or_real_state_change_permits_confirmation(self):
        g=cg.Guard()
        for _ in range(2):self.assertTrue(g.allow(['government'],'a'))
        self.assertTrue(g.allow(['science'],'a'))
        self.assertTrue(g.allow(['government'],'b'))

    def test_oscillating_dialog_or_missing_memory_cannot_clear_old_retry_history(self):
        g=cg.Guard()
        for _ in range(2):g.allow(['end_turn'],'a');g.allow(['unclassified'],None)
        self.assertFalse(g.allow(['end_turn'],None));self.assertFalse(g.allow(['unclassified'],'a'))

    def test_water_animation_does_not_change_popup_context(self):
        f=screen('overnight_notice_mapmaking');before=cg.context(f)
        self.assertEqual(before[0],'dialog_text')
        f.img.paste('purple',(180,10,300,80))
        self.assertEqual(cg.context(f),before)

    def test_portrait_animation_does_not_change_diplomacy_context(self):
        f=screen('overnight_diplomacy_lincoln');before=cg.context(f)
        f.img.paste('purple',(0,0,320,130))
        self.assertEqual(cg.context(f),before)

    def test_unknown_graphics_do_not_establish_dialog_progress(self):
        for color in ('purple','green'):
            self.assertEqual(cg.context(Frame(Image.new('RGB',(320,200),color))),['unclassified'])

    def test_observed_option_checkbox_changes_allow_legitimate_startup_toggles(self):
        f=Frame(Image.new('RGB',(320,200),'purple'))
        def text(px,x0,x1,y,**kw):
            return {24:'AutoSave',40:'Animations',56:'Enemy Moves'}.get(y,'') if (x0,x1)==(34,128) else ''
        with patch('confirmation_guard.ocr.read_line',side_effect=text):
            before=cg.context(f)
            f.img.paste('black',(28,24,35,25))
            after=cg.context(f)
        self.assertEqual(before[0],'game_options');self.assertNotEqual(before,after)

    def test_actual_left_options_overlay_takes_priority_over_end_turn_behind_it(self):
        f=screen('enter_guard_options_overlay')
        self.assertTrue(f.is_map_view());self.assertTrue(f.end_of_turn())
        self.assertTrue(f.has_popup())
        self.assertEqual(cg.context(f)[0],'game_options')

    def test_real_ocean_band_does_not_create_popup_and_unit_panel_is_available(self):
        f=screen('enter_guard_ocean_map')
        self.assertTrue(f.is_map_view());self.assertFalse(f.has_popup())
        self.assertEqual(cg.context(f)[0],'unit_panel')

    def test_find_city_overlay_does_not_consume_end_turn_attempts(self):
        f=screen('enter_guard_find_city')
        self.assertTrue(f.end_of_turn())
        context=cg.context(f)
        self.assertEqual(context,['find_city','Uruk'])
        g=cg.Guard()
        self.assertTrue(g.allow(context,'same'));self.assertTrue(g.allow(context,'same'))
        self.assertFalse(g.allow(context,'same'))
        self.assertTrue(g.allow(['end_turn'],'same'))

    def test_find_city_title_requires_its_closed_overlay_border(self):
        f=screen('enter_guard_find_city');f.img.putpixel((64,78),(235,235,235))
        self.assertNotEqual(cg.context(f)[0],'find_city')

    def test_white_flat_map_band_also_needs_a_closed_dialog(self):
        f=screen('enter_guard_ocean_map');f.img.paste((235,235,235),(160,167,280,174))
        self.assertFalse(f.has_popup())

    def test_lost_focus_is_rejected_before_any_new_capture(self):
        b=self.bot()
        with patch('civbot.winio.ready',return_value=False),self.assertRaises(winio.NotFocused):
            b.press('enter')
        b.grab.assert_not_called()

    def snapshot(self,kind=2,flags=0,moves=3,year=100):
        raw=bytearray(8*128*12);k=128*12
        raw[k:k+12]=bytes([flags,20,20,kind,moves,0,0,0,0,0,0,2])
        return SimpleNamespace(field=lambda name:bytes(raw) if name=='units' else bytes(80),
            cities=lambda me:[dict(id=2,x=20,y=20,size=2,owner=1,production=2)],year=year,
            gold=lambda me:100,tax_rate=lambda me:40,science_rate=lambda me:20,government=lambda me:'Monarchy')

    def test_city_unit_hiding_and_selection_bits_are_not_game_progress(self):
        a=cg.memory_progress(self.snapshot(),1)
        self.assertEqual(a,cg.memory_progress(self.snapshot(kind=255,flags=4),1))
        self.assertNotEqual(a,cg.memory_progress(self.snapshot(moves=0),1))
        self.assertNotEqual(a,cg.memory_progress(self.snapshot(year=101),1))

    def bot(self):
        b=Bot.__new__(Bot);b.hwnd=1;b.recorder=Mock();b.turns_seen={1};b.state=None
        b.grab=Mock(return_value=Frame(Image.new('RGB',(320,200),'purple')))
        b.snap=Mock(return_value=None);b.save_recent_frames=Mock()
        return b

    def test_global_guard_survives_different_callers_and_saves_evidence_before_stop(self):
        b=self.bot()
        def first():b.press('enter')
        def second():b.press('enter')
        with tempfile.TemporaryDirectory(dir='build') as tmp,patch('civbot.winio.key') as key:
            b.snapshot=Mock(return_value=str(Path(tmp)/'enter_stalled.png'))
            first();second()
            with self.assertRaisesRegex(BotStop,'enter_stalled'):first()
            self.assertEqual(key.call_count,2)
            b.save_recent_frames.assert_called_once_with('enter_stalled')
            data=json.loads((Path(tmp)/'enter_stalled.json').read_text())
            self.assertEqual(data['purpose'],'first');self.assertEqual(data['context'],['unclassified'])
            sent=[c for c in b.recorder.event.call_args_list if c.args[0]=='input_sent']
            self.assertEqual([c.kwargs['purpose'] for c in sent],['first','second'])

    def test_unsent_focus_failure_does_not_use_confirmation_budget(self):
        b=self.bot()
        with patch('civbot.winio.key',side_effect=winio.NotFocused):
            for _ in range(3):
                with self.assertRaises(winio.NotFocused):b.press('enter')
        self.assertTrue(b.enter_guard.allow(['unclassified']))

    def test_non_enter_input_is_logged_without_extra_capture(self):
        b=self.bot()
        with patch('civbot.winio.key') as key:b.press('up')
        key.assert_called_once_with('up');b.grab.assert_not_called()
        self.assertIn('source_line',b.recorder.event.call_args.kwargs)

    def test_external_stop_captures_current_and_recent_frames(self):
        b=self.bot();b.snapshot=Mock();b.save_stop_evidence()
        b.snapshot.assert_called_once_with('stop_requested')
        b.save_recent_frames.assert_called_once_with('stop_requested')

    def test_external_stop_survives_capture_failure(self):
        b=self.bot();b.snapshot=Mock(side_effect=ValueError('empty window'))
        b.save_stop_evidence()


if __name__=='__main__':unittest.main()
