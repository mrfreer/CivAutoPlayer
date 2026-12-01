import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
import campaign_trace


class CampaignTraceTests(unittest.TestCase):
    def snapshot(self):
        data=bytearray(8*128*12);offset=(128+24)*12
        data[offset:offset+12]=bytes([0,50,31,255,0,0,0,0,0,0,0,21])
        own=dict(id=12,civ=1,x=49,y=31,home=21,type='Catapult')
        enemy=dict(id=24,civ=4,x=51,y=32,type='Catapult')
        return SimpleNamespace(units=lambda:[own,enemy],field=lambda n:bytes(data),
            cities=lambda me:[dict(id=21,name='Byzantium')],native_turn=233,
            selection_signature=lambda:bytes([1,0,12,0,12,0]))

    def test_absent_friendly_slot_keeps_raw_bytes_not_enemy_id(self):
        result=campaign_trace.evidence(self.snapshot(),1,{12,24})
        slot=result['slots'][1]
        self.assertIsNone(slot['decoded'])
        self.assertEqual(bytes.fromhex(slot['raw_hex'])[3],255)
        self.assertEqual(result['nearby_foreign_units'][0]['civ'],4)
        self.assertEqual(result['home_supported_units'][0]['id'],12)
        json.dumps(result)
        self.assertEqual(result['selector_hex'],'01000c000c00')

    def test_disabled_trace_does_not_read_state(self):
        bot=Mock()
        with patch.dict('os.environ',{'CIV_CAMPAIGN_TRACE':'0'}):campaign_trace.record(bot,'refresh')
        bot.snap.assert_not_called();bot.recorder.event.assert_not_called()

    def test_refresh_deduplicates_and_keeps_missing_reserved_id(self):
        bot=SimpleNamespace(recorder=Mock(),campaign=SimpleNamespace(members={12:{}},phase='march'),
            campaign_trace_ids={24},my_civ=lambda s:1,turns_seen={1,2,3})
        with patch.dict('os.environ',{'CIV_CAMPAIGN_TRACE':'1'}):
            campaign_trace.record(bot,'refresh',snapshot=self.snapshot())
            campaign_trace.record(bot,'refresh',snapshot=self.snapshot())
        bot.recorder.event.assert_called_once()
        self.assertEqual(bot.recorder.event.call_args.kwargs['tracked_ids'],[12,24])

    def test_snapshot_failure_is_reported_without_input(self):
        bot=SimpleNamespace(recorder=Mock(),campaign=SimpleNamespace(members={24:{}},phase='march'),
            snap=Mock(side_effect=OSError('unreadable')))
        with patch.dict('os.environ',{'CIV_CAMPAIGN_TRACE':'1'}):campaign_trace.record(bot,'refresh')
        self.assertEqual(bot.recorder.event.call_args.args[0],'campaign_trace_unavailable')
