from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
import unittest
from PIL import Image
import worker_notice as N
import terrain as T
import workers
from civbot import Frame,Bot,UnitInfo,BotStop

FIXTURES=Path(__file__).parent/'tests/fixtures'


def frame(name):
    with Image.open(FIXTURES/name) as im:return Frame(im.convert('RGB').resize((320,200),0))


class WorkerNoticeTests(unittest.TestCase):
    def setUp(self):
        self.note=frame('irrigation_civilization_note.png');self.map=frame('irrigation_hidden_note.png')
        self.ctx=dict(unit_id=4,job='irrigate',location=(33,30),civ=1,native_turn=106,issued=100)
        self.unit=dict(id=4,type='Settlers',x=33,y=30,moves=1)
        self.blocked=SimpleNamespace(native_turn=106,civ_id=lambda name:1,units=lambda me:[self.unit],
            selected_unit_id=lambda me:None,selection_diagnostics=lambda me:dict(layout_verified=True,owner=-3988,displayed=5114,cursor=4))
        self.ready=SimpleNamespace(native_turn=106,civ_id=lambda name:1,units=lambda me:[self.unit],
            selected_unit_id=lambda me:4,selection_diagnostics=lambda me:dict(layout_verified=True,owner=1,displayed=4,cursor=4))
        self.now=101

    def bot(self):
        b=Bot.__new__(Bot);b.worker_order_pending=dict(self.ctx);b.turns_seen={1};b.recorder=Mock()
        b.bad_jobs=set();b.worker_jobs={4:object()};b.pending_job=(4,(33,30),'irrigate')
        b.snap=Mock(return_value=self.blocked);b.sync_game_clock=Mock(return_value=self.ready)
        b.my_civ=Mock(return_value=1);b.grab=Mock(return_value=self.map);b.press=Mock()
        b.should_stop=Mock(return_value=False);b.snapshot=Mock()
        return b

    def sleep(self,n):self.now+=n

    def test_exact_header_recognized_as_popup_even_with_playable_underlying_panel(self):
        self.assertEqual(N.signature(self.note),'civilization_note')
        self.assertTrue(self.note.is_map_view());self.assertTrue(self.note.has_popup())
        self.assertIsNone(N.signature(self.map))
        complete=frame('irrigation_complete_note.png')
        self.assertEqual(N.signature(complete),'civilization_note');self.assertTrue(complete.has_popup())

    def test_map_motion_ignored_but_changed_title_or_border_rejected(self):
        f=Frame(self.note.img.copy());f.img.paste('purple',(80,40,320,200))
        self.assertEqual(N.signature(f),'civilization_note')
        for xy in ((122,19),(56,16)):
            f=Frame(self.note.img.copy());f.img.putpixel(xy,(235,235,235))
            self.assertIsNone(N.signature(f))

    def test_other_saved_scenes_do_not_match_notice_header(self):
        for path in FIXTURES.glob('*.png'):
            if path.name in ('irrigation_civilization_note.png','irrigation_complete_note.png','failure_id_worker.png','zoc_red_note.png'):continue
            with Image.open(path) as im:
                if im.width*200!=im.height*320:continue
                self.assertIsNone(N.signature(Frame(im.convert('RGB').resize((320,200),0))),path.name)
        self.assertEqual(N.signature(frame('failure_id_worker.png')),'civilization_note')

    def test_hidden_rejection_requires_recent_job_exact_slot_position_and_layout(self):
        info=UnitInfo(self.map.panel_lines())
        self.assertTrue(N.hidden_rejection(self.blocked,1,info,self.ctx,101))
        for ctx in ({**self.ctx,'issued':0},{**self.ctx,'unit_id':5},{**self.ctx,'native_turn':105},
                    {**self.ctx,'location':(34,30)},{**self.ctx,'job':'diplomacy'}):
            self.assertFalse(N.hidden_rejection(self.blocked,1,info,ctx,101))
        self.assertFalse(N.hidden_rejection(self.ready,1,info,self.ctx,101))

    def test_rejected_job_is_remembered_and_escape_recovers_without_unit_orders(self):
        b=self.bot()
        with patch('civbot.time.monotonic',side_effect=lambda:self.now),patch('civbot.time.sleep',side_effect=self.sleep):
            self.assertTrue(b.handle_worker_notice(self.note))
        b.press.assert_called_once_with('esc');self.assertIn(((33,30),'irrigate'),b.bad_jobs)
        self.assertNotIn(4,b.worker_jobs);self.assertIsNone(b.worker_order_pending)
        self.assertIsNone(b.pending_job);self.assertIsNone(b.unit_readiness_wait)

    def test_hidden_note_cancel_requires_context_and_uses_escape_only(self):
        b=self.bot()
        with patch('civbot.time.monotonic',side_effect=lambda:self.now),patch('civbot.time.sleep',side_effect=self.sleep):
            self.assertTrue(b.handle_worker_notice(self.map))
        b.press.assert_called_once_with('esc')
        b=self.bot();b.worker_order_pending=None
        self.assertFalse(b.handle_worker_notice(self.map));b.press.assert_not_called()

    def test_unchanged_note_stops_after_one_cancel_without_spamming_keys(self):
        b=self.bot();b.grab.return_value=self.note
        with patch('civbot.time.monotonic',side_effect=lambda:self.now),patch('civbot.time.sleep',side_effect=self.sleep):
            with self.assertRaisesRegex(BotStop,'worker_notice_stalled'):b.handle_worker_notice(self.note)
        b.press.assert_called_once_with('esc');b.snapshot.assert_called_once()


class IrrigationWaterTests(unittest.TestCase):
    def world(self,source_type=T.PLAINS,flags=0):
        raw=bytearray(320*200)
        for y in range(50):
            for x in range(80):raw[y*320+x]=T.PLAINS
        raw[10*320+11]=source_type;raw[110*320+11]=flags
        return T.WorldMap(bytes(raw))

    def test_irrigated_city_is_not_a_water_source(self):
        w=self.world(flags=T.CITY|T.IRRIGATION)
        self.assertFalse(w.water_access(10,10));self.assertNotIn('irrigate',workers.possible_jobs(w,10,10))

    def test_noncity_irrigation_and_actual_water_remain_sources(self):
        self.assertTrue(self.world(flags=T.IRRIGATION).water_access(10,10))
        for kind in (T.OCEAN,T.RIVER):
            self.assertTrue(self.world(kind,T.CITY|T.IRRIGATION).water_access(10,10))


if __name__=='__main__':unittest.main()
