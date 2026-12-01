import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import experiments
import production_codes


class ProductionCodeTests(unittest.TestCase):
    def state(self, code):
        return SimpleNamespace(cities=lambda me: [dict(name='Rome', production=code)],
                               unit_type=lambda code: dict(name='Phalanx'))

    def test_latest_run_all_six_recorded_buildings_and_wonders(self):
        fixture = json.loads((Path(__file__).parent / 'tests/fixtures/building-production-20261125.json').read_text())
        self.assertEqual(len(fixture['cases']), 6)
        for case in fixture['cases']:
            with self.subTest(case=case):
                status, evidence = experiments.verify_production(self.state(case['production']), 6, 'Rome', case['selected'])
                self.assertEqual(status, 'verified')
                self.assertEqual(evidence['observed_action'], case['selected'])

    def test_building_mismatch_is_not_verification(self):
        status, evidence = experiments.verify_production(self.state(250), 1, 'Rome', 'Temple')
        self.assertEqual(status, 'mismatch')
        self.assertEqual(evidence['observed_action'], 'Library')
        self.assertEqual(experiments.verify_production(self.state(252), 1, 'Rome', 'Phalanx')[0], 'mismatch')
        self.assertEqual(experiments.verify_production(self.state(2), 1, 'Rome', 'Temple')[0], 'mismatch')

    def test_boundaries_unknown_codes_and_missing_memory(self):
        self.assertEqual(production_codes.decode(255), 'Palace')
        self.assertEqual(production_codes.decode(211), 'Cure for Cancer')
        for code in (-1, 28, 128, 210, 256, None, True, '252', 252.0):
            self.assertEqual(experiments.verify_production(self.state(code), 1, 'Rome', 'Temple')[0], 'unverified')
        self.assertEqual(experiments.verify_production(None, 1, 'Rome', 'Temple')[0], 'unverified')
        self.assertEqual(experiments.verify_production(self.state(252), 1, 'Missing', 'Temple')[0], 'unverified')

    def test_game_spelling_aliases(self):
        self.assertEqual(experiments.verify_production(self.state(238), 1, 'Rome', 'Recycling Cntr.')[0], 'verified')
        self.assertEqual(experiments.verify_production(self.state(219), 1, 'Rome', "J.S.Bach's Cathedral")[0], 'verified')

    @patch('civbot.time.sleep')
    def test_building_overlay_recovery_requires_memory_and_highlight_agreement(self, sleep):
        from civbot import Bot
        for code, highlight, expected_inputs in ((252, 0, 1), (250, 0, 0), (252, None, 0)):
            bot = Bot.__new__(Bot)
            bot.snap = Mock(return_value=self.state(code))
            bot.my_civ = Mock(return_value=1)
            bot.press = Mock()
            bot.recorder = None
            done = SimpleNamespace(is_city_screen=lambda: True)
            bot.grab = Mock(return_value=done)
            frame = object()
            menu = ('Rome', [('Temple', 10, 100)])
            with patch('civbot.production.read_menu', side_effect=lambda f: menu if f is frame else None), patch('civbot.production.highlighted_item', return_value=highlight):
                bot.close_committed_production(frame, 'Rome', 'Temple')
            self.assertEqual(bot.press.call_count, expected_inputs)


if __name__ == '__main__':
    unittest.main()
