import json,struct,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
import turn_accounting as accounting
import gamestate,winio,outcomes,batch,experiments
from civbot import Bot,BotStop,GameTurnChanged


class TurnAccountingTests(unittest.TestCase):
    def test_save_relative_count_is_independent_of_absolute_game_age(self):
        clock=accounting.Clock();self.assertEqual(len(clock),0)
        clock.observe(230,600)
        self.assertEqual((len(clock),clock.elapsed),(1,0))
        clock.observe(240,800)
        self.assertEqual((len(clock),clock.elapsed),(11,10))

    def test_repeated_reads_and_skipped_observations_are_not_extra_fake_turns(self):
        clock=accounting.Clock()
        for _ in range(10):clock.observe(2,-3960)
        clock.observe(5,-3900)
        self.assertEqual(clock.elapsed,3);self.assertEqual(clock.observations,2)
        self.assertEqual(clock.skipped,2)

    def test_calendar_boundaries_do_not_change_turn_increment(self):
        for before,year,next_year in ((199,-20,1),(249,980,1000),(250,1000,1010),
                                     (300,1500,1505),(350,1750,1752),(400,1850,1851)):
            clock=accounting.Clock();clock.observe(before,year);clock.observe(before+1,next_year)
            self.assertEqual(clock.elapsed,1)

    def test_regressions_and_incoherent_samples_are_rejected(self):
        clock=accounting.Clock();clock.observe(50,-3000)
        for t,y in ((49,-3020),(51,-3000),(True,-3980)):
            with self.assertRaises(ValueError):clock.observe(t,y)
        self.assertEqual(clock.current,50)

    def snapshot(self,turn,year=None):
        profile=json.loads((Path(__file__).parent/'tests/fixtures/memory_selection_profile.json').read_text())
        raw=bytearray(gamestate.SPAN_HI-gamestate.SPAN_LO)
        for name in ('unit_types','tech_table'):
            off,size=gamestate.LAYOUT[name];raw[off-gamestate.SPAN_LO:off-gamestate.SPAN_LO+size]=bytes.fromhex(profile[name])
        struct.pack_into('<H',raw,gamestate.LAYOUT['turn_counter'][0]-gamestate.SPAN_LO,turn)
        struct.pack_into('<h',raw,gamestate.LAYOUT['year'][0]-gamestate.SPAN_LO,accounting.year_at(turn) if year is None else year)
        return gamestate.Snapshot(bytes(raw))

    def test_native_field_version_gate_and_calendar_crosscheck(self):
        for t in (0,2,146,200,230,250,251,301,351,401,650):
            self.assertEqual(self.snapshot(t).native_turn,t)
        self.assertIsNone(self.snapshot(51,-3000).native_turn)
        s=self.snapshot(50);raw=bytearray(s.raw)
        raw[gamestate.LAYOUT['unit_types'][0]-gamestate.SPAN_LO]^=1
        self.assertIsNone(gamestate.Snapshot(bytes(raw)).native_turn)

    def bot(self,turn=50,limit=10):
        b=Bot.__new__(Bot);b.hwnd=1;b.game_clock=accounting.Clock();b.turns_seen=b.game_clock
        b.game_clock.observe(turn,accounting.year_at(turn));b.max_turns=limit
        b.recorder=Mock();b.record_observation=Mock();b.idle_sig=None;b.idle_warned=False
        return b

    def test_limit_blocks_key_and_mouse_before_sending_another_action(self):
        for send in (lambda:winio.key('space'),lambda:winio.click(1,100,100)):
            b=self.bot();b.snap=Mock(return_value=self.snapshot(60))
            with patch.object(winio,'TARGET_HWND',1),patch.object(winio,'_send') as native_send:
                with self.assertRaises(BotStop) as caught:
                    with winio.guard_inputs(b.guard_game_input):send()
                self.assertEqual(caught.exception.reason,'turn_limit')
                native_send.assert_not_called();self.assertIsNone(winio.INPUT_GUARD)
            self.assertEqual(b.game_clock.elapsed,10)

    def test_remaining_keys_from_previous_turn_are_discarded_before_budget_end(self):
        b=self.bot();b.snap=Mock(return_value=self.snapshot(51))
        with patch.object(winio,'TARGET_HWND',1),patch.object(winio,'_send') as native_send:
            with self.assertRaises(GameTurnChanged):
                with winio.guard_inputs(b.guard_game_input):winio.key('space')
            native_send.assert_not_called()
        self.assertEqual(b.game_clock.elapsed,1)

    def test_stop_request_blocks_keyboard_and_mouse_before_native_input(self):
        for send in (lambda:winio.key('space'), lambda:winio.click(1,100,100)):
            for checks in ([True], [False, True]):
                with self.subTest(checks=checks, send=send):
                    b=self.bot();b.should_stop=Mock(side_effect=checks)
                    b.sync_game_clock=Mock(return_value=self.snapshot(50))
                    with patch.object(winio,'TARGET_HWND',1),patch.object(winio,'_send') as native_send:
                        with self.assertRaises(BotStop) as caught:
                            with winio.guard_inputs(b.guard_game_input):send()
                        self.assertEqual(caught.exception.reason,'user_stop')
                        native_send.assert_not_called()
                    self.assertEqual(b.sync_game_clock.call_count, len(checks)-1)

    def test_unavoidable_overshoot_is_not_reported_as_exact_limit(self):
        b=self.bot();b.snap=Mock(return_value=self.snapshot(61))
        with self.assertRaises(BotStop) as caught:b.sync_game_clock(stop_at_limit=True)
        self.assertEqual(caught.exception.reason,'turn_horizon_overshot')
        self.assertEqual(b.game_clock.elapsed,11)
        self.assertEqual(b.game_clock.skipped,10)

    def test_missing_native_clock_stops_without_ocr_fallback(self):
        b=self.bot();b.snap=Mock(return_value=SimpleNamespace(native_turn=None))
        with patch('civbot.time.sleep'),self.assertRaises(BotStop) as caught:
            b.guard_game_input(1)
        self.assertEqual(caught.exception.reason,'game_clock_unavailable')
        self.assertEqual(b.game_clock.current,50)

    def test_retries_a_transient_incoherent_clock_without_counting_it(self):
        b=self.bot();b.snap=Mock(side_effect=[self.snapshot(51,-3000),self.snapshot(51)])
        with patch('civbot.time.sleep'):b.sync_game_clock()
        self.assertEqual(b.game_clock.elapsed,1)

    def test_recorder_and_classification_use_actual_native_boundary(self):
        with tempfile.TemporaryDirectory(dir='build') as tmp:
            meta=dict(turn_limit=10,turn_accounting=accounting.VERSION)
            recorder=experiments.EpisodeRecorder(tmp,meta);clock=accounting.Clock()
            for native in (230,240):
                change=clock.observe(native,accounting.year_at(native));recorder.event('game_clock',turn=len(clock),**change)
                o=dict(metrics=dict(cities=0,population=0,techs=0,units=0,gold=0,disorder_cities=0),
                       cities=[],units=[],techs=[],clock=clock.evidence())
                recorder.observe(o,len(clock))
            recorder.finish('turn_limit')
            summary=json.loads((recorder.directory/'summary.json').read_text())
            self.assertEqual(summary['completed_turns'],10)
            self.assertTrue(summary['horizon_exact']);self.assertTrue(summary['final_observation_at_boundary'])
            self.assertEqual(summary['outcome']['source'],'native_game_counter')
            self.assertEqual(batch.classify(summary),'horizon')

    def test_invalid_native_horizon_is_not_accepted_like_a_legacy_counter(self):
        summary=dict(reason='turn_limit',completed_turns=11,turn_accounting=accounting.VERSION,
                     horizon_exact=False,game_clock=dict(elapsed_turns=11))
        self.assertEqual(batch.classify(summary),'technical_failure')
        self.assertEqual(outcomes.classify(dict(turn_limit=10,turn_accounting=accounting.VERSION),summary)['outcome'],'technical_failure')
