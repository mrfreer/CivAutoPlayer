import unittest
from emulator_turbo_trial import Turbo,parse_cycles


class TurboTests(unittest.TestCase):
    def test_actual_and_fixed_title_formats(self):
        self.assertEqual(parse_cycles('DOSBox 0.74-3, Cpu speed:    10000 cycles, Frameskip 0'),10000)
        self.assertEqual(parse_cycles('Cpu Speed: fixed 20000 cycles'),20000)
        self.assertIsNone(parse_cycles('CPU max'))
    def test_boost_and_restore_are_verified_and_interval_is_recorded(self):
        cycles=[10000];changes=[]
        def change(d):cycles[0]+=d*10000;changes.append(d)
        t=Turbo(lambda:cycles[0],change,True,iter([0,2]).__next__)
        t.begin(20);t.finish('native_turn_changed')
        self.assertEqual(cycles,[10000]);self.assertEqual(changes,[1,-1])
        self.assertFalse(t.active);self.assertEqual(t.intervals[0]['seconds'],2)

    def test_control_measures_without_changing_emulator(self):
        t=Turbo(lambda:10000,lambda d:self.fail('control changed cycles'),False,iter([0,1]).__next__)
        t.begin(2);t.finish('before_next_game_input')
        self.assertFalse(t.intervals[0]['boosted'])

    def test_unexpected_initial_cycles_do_not_send_shortcut(self):
        t=Turbo(lambda:12000,lambda d:self.fail('unexpected shortcut'),True)
        with self.assertRaises(RuntimeError):t.begin(1)

    def test_failed_restore_stops_instead_of_authorizing_game_input(self):
        cycles=[10000]
        def change(d):
            if d>0:cycles[0]=20000
        t=Turbo(lambda:cycles[0],change,True)
        t.begin(1)
        with self.assertRaisesRegex(RuntimeError,'restoration'):t.finish('before_next_game_input')


if __name__=='__main__':unittest.main()
