import unittest
from unittest.mock import Mock,patch
from civbot import Bot,GameTurnChanged
import winio
import diplomacy
from test_menus import screen


class ControllerTimingTests(unittest.TestCase):
    def test_faster_key_path_keeps_immediate_guard_and_sends_only_once(self):
        for fast,checks in ((False,2),(True,1)):
            b=Bot.__new__(Bot);b.hwnd=123;b.fast_controller=fast;b.recorder=None
            guard=Mock()
            def key(*args,**kwargs):
                winio.INPUT_GUARD(b.hwnd)  # same immediate guard as winio.key
            with patch('winio.INPUT_GUARD',guard),patch('winio.key',side_effect=key) as send:
                b.press('kp6')
            self.assertEqual(guard.call_count,checks)
            send.assert_called_once_with('kp6')

    def test_fast_key_still_aborts_on_native_turn_change(self):
        b=Bot.__new__(Bot);b.hwnd=123;b.fast_controller=True;b.recorder=None
        guard=Mock(side_effect=GameTurnChanged())
        sent=[]
        def key(*args,**kwargs):
            winio.INPUT_GUARD(b.hwnd)
            sent.append(args)
        with patch('winio.INPUT_GUARD',guard),patch('winio.key',side_effect=key):
            with self.assertRaises(GameTurnChanged):b.press('kp6')
        self.assertEqual(sent,[])

    def test_fast_ordinary_wait_polls_earlier_without_shortening_timeout(self):
        b=Bot.__new__(Bot);b.fast_controller=True
        before=screen('emissary_zulu_false_stall');after=screen('failure_end_turn')
        b.grab=Mock(return_value=after)
        # Test polling cadence independently of screenshot recognition cost.
        with patch('civbot.time.sleep') as sleep, patch('civbot.time.time',side_effect=[0,.05]):
            self.assertTrue(b.wait_change(before,menu_reader=diplomacy.emissary_signature))
        sleep.assert_called_once_with(.05)

    def test_fast_mode_preserves_two_sample_diplomacy_spacing(self):
        b=Bot.__new__(Bot);b.fast_controller=True
        before=screen('emissary_zulu_false_stall');after=screen('failure_end_turn')
        b.grab=Mock(side_effect=[after,before,after,after])
        # Assert the sample cadence independently of host CPU contention while
        # OCR runs. Sleeping is already mocked, so use its matching fake clock.
        with patch('civbot.time.sleep') as sleep, patch('civbot.time.time',side_effect=[0,.15,.30,.45,.60]):
            self.assertTrue(b.wait_change(before,menu_reader=diplomacy.emissary_signature,stable_samples=2))
        self.assertEqual(sleep.call_count,4)
        self.assertTrue(all(c.args==(.15,) for c in sleep.call_args_list))


if __name__=='__main__':unittest.main()
