import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from city_productivity import Monitor


class ProductivityTests(unittest.TestCase):
    def setUp(self):
        self.monitor = Monitor()
        self.city = dict(id=1, name='Athens', owner=1, x=5, y=8, size=3,
                         production=4, buildings=0, disorder=False, food=12, shields=8)

    def observe(self, turn, units=(), government='Despotism', **changes):
        return self.monitor.observe(turn, [{**self.city, **changes}], units, government)[1]

    def test_stalls_require_three_native_intervals(self):
        for turn in range(3):
            self.assertEqual(self.observe(turn)['status'], 'insufficient_history')
        report = self.observe(3)
        self.assertEqual(report['findings'], ['food_reserves_stalled', 'shield_reserves_stalled'])
        self.assertIn('support_cost_unmeasured', report['limitations'])
        json.dumps(report, allow_nan=False)

    def test_repeat_reads_do_not_create_evidence_or_mutate_cache(self):
        report = self.observe(0)
        report['findings'].append('invented')
        for _ in range(10):
            self.assertEqual(self.observe(0)['findings'], [])
        self.assertEqual(self.observe(1)['evidence']['comparable_intervals'], 1)

    def test_positive_accumulation_and_declining_food(self):
        for turn in range(4):
            report = self.observe(turn, food=12-turn, shields=8+turn)
        self.assertEqual(report['findings'], ['food_reserves_falling', 'slow_shield_accumulation'])
        for turn in range(4, 8):
            report = self.observe(turn, food=12+turn, shields=8+3*turn)
        self.assertEqual(report['status'], 'no_bottleneck_observed')

    def test_growth_completion_switch_capture_and_missing_data_reset_window(self):
        for change in (dict(size=4, food=0), dict(shields=0), dict(production=7),
                       dict(owner=2), dict(x=9), dict(buildings=1), dict(food=None)):
            with self.subTest(change=change):
                self.monitor = Monitor()
                for turn in range(4):
                    self.observe(turn)
                report = self.observe(4, **change)
                self.assertEqual(report['status'], 'insufficient_history')

    def test_gap_rewind_roster_and_government_changes_reset(self):
        for turn, kwargs in ((8, {}), (0, {}), (4, {'government': 'Monarchy'}),
                             (4, {'units': [dict(id=2, type='Militia', home=1)]})):
            self.monitor = Monitor()
            for t in range(4):
                self.observe(t)
            self.assertEqual(self.observe(turn, **kwargs)['status'], 'insufficient_history')

    def test_disorder_is_immediate_and_not_diagnosed_as_support(self):
        for turn in range(4):
            report = self.observe(turn, disorder=True)
        self.assertEqual(report['findings'], ['civil_disorder'])

    def test_removed_city_history_is_discarded(self):
        for turn in range(4):
            self.observe(turn)
        self.monitor.observe(4, [], [], 'Despotism')
        self.assertEqual(self.observe(5)['status'], 'insufficient_history')

    def test_bot_records_once_per_turn(self):
        from civbot import Bot
        bot = Bot.__new__(Bot)
        bot.recorder = Mock()
        state = SimpleNamespace(native_turn=0, cities=lambda me: [self.city],
                                units=lambda me: [], government=lambda me: 'Despotism')
        bot.observe_city_productivity(state, 1)
        bot.observe_city_productivity(state, 1)
        self.assertEqual(bot.recorder.event.call_count, 1)
        self.assertEqual(bot.recorder.event.call_args.args, ('city_productivity',))

    def test_bot_skips_snapshot_without_native_clock(self):
        from civbot import Bot
        bot = Bot.__new__(Bot)
        self.assertEqual(bot.observe_city_productivity(SimpleNamespace(), 1), {})


if __name__ == '__main__':
    unittest.main()
