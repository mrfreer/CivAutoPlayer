import io
import json
import unittest
import urllib.error
from types import SimpleNamespace
from unittest.mock import Mock, patch, mock_open

import brain
from civbot import Bot, UnitInfo
from PIL import Image
from test_menus import screen
from test_scouts import ScoutTests


class RecoveryTests(unittest.TestCase):
    def test_real_dimmed_map_waits_without_sending_keys(self):
        frame = screen('dimmed_map')
        self.assertFalse(frame.is_map_view())
        self.assertTrue(frame.is_dimmed_map())
        bot = Bot.__new__(Bot)
        bot.grab = Mock(return_value=frame)
        bot.press, bot.snapshot = Mock(), Mock()
        with patch('civbot.time.sleep'), patch('civbot.time.monotonic', return_value=10):
            bot.step()
        self.assertEqual(bot.dimmed_since, 10)
        bot.press.assert_not_called()
        bot.snapshot.assert_not_called()

    def test_dimmed_map_wait_is_bounded(self):
        bot = Bot.__new__(Bot)
        bot.grab = Mock(return_value=screen('dimmed_map'))
        bot.dimmed_since = 0
        bot.press, bot.snapshot = Mock(), Mock()
        with patch('civbot.time.monotonic', return_value=6), self.assertRaises(KeyboardInterrupt):
            bot.step()
        bot.press.assert_not_called()
        bot.snapshot.assert_called_once()

    def test_fade_can_pass_through_black_before_map_returns(self):
        from civbot import Frame
        bot = Bot.__new__(Bot)
        bot.grab = Mock(side_effect=[screen('dimmed_map'),
                        Frame(Image.new('RGB', (320, 200))), screen('crowded_map')])
        bot.press, bot.snapshot, bot.track_year = Mock(), Mock(), Mock()
        bot.diplo_before, bot.max_turns = None, None
        bot.empire_actions = Mock(return_value=True)
        with patch('civbot.time.sleep'), patch('civbot.time.monotonic', side_effect=[0, .2]):
            bot.step()
            bot.step()
            bot.step()
        self.assertIsNone(bot.dimmed_since)
        bot.press.assert_not_called()
        bot.snapshot.assert_not_called()
        bot.track_year.assert_called_once()

    def test_recent_screen_evidence_is_sampled_and_bounded(self):
        bot = Bot.__new__(Bot)
        image = Image.new('RGB', (320, 200), 'red')
        with patch('civbot.winio.capture', return_value=image), \
                patch('civbot.time.monotonic', side_effect=[0, .1] + list(range(1, 26))):
            bot.hwnd = 123
            bot.grab()
            bot.grab()
            self.assertEqual(len(bot.recent_frames), 1)
            for _ in range(25):
                bot.grab()
        self.assertEqual(len(bot.recent_frames), 20)
        image.putpixel((0, 0), (0, 0, 0))
        self.assertEqual(bot.recent_frames[-1][1].getpixel((0, 0)), (255, 0, 0))

    def test_crowded_unit_panel_is_still_a_playable_map(self):
        frame = screen('crowded_map')
        self.assertTrue(frame.is_map_view())
        self.assertFalse(frame.has_popup())
        self.assertTrue(UnitInfo(frame.panel_lines()).valid)

    def test_unknown_fullscreen_never_gets_blind_confirmation_keys(self):
        bot = Bot.__new__(Bot)
        bot.handle_danger = Mock(return_value=False)
        bot.handle_quiz = Mock(return_value=False)
        bot.handle_diplomacy = Mock(return_value=False)
        bot.handle_menus = Mock(return_value=False)
        bot.handle_continue = Mock(return_value=False)
        bot.want_change, bot.verbose, bot.recorder = False, False, None
        bot.unknown_since = 0
        bot.press, bot.snapshot = Mock(), Mock(return_value='unknown.png')
        frame = SimpleNamespace(img=Image.new('RGB', (320, 200)), emissary_prompt=lambda: None,
                                is_city_screen=lambda: False, is_bordered_page=lambda: False)
        with patch('civbot.time.monotonic', return_value=4), self.assertRaises(KeyboardInterrupt):
            bot.handle_fullscreen(frame)
        bot.press.assert_not_called()

    def test_longer_model_warmup_restores_gameplay_budget_even_on_error(self):
        bot = brain.Brain('test', timeout=20)
        observed = []
        def fail(*args):
            observed.append(bot.timeout)
            raise RuntimeError('load failed')
        bot.ask = Mock(side_effect=fail)
        with self.assertRaises(RuntimeError):
            bot.warmup()
        self.assertEqual(observed, [120])
        self.assertEqual(bot.timeout, 20)

    def test_slow_model_falls_back_then_cools_down_and_reports_thinking(self):
        bot = brain.Brain('test', log=Mock(), timeout=20)
        bot.status = Mock()
        with patch('brain.urllib.request.urlopen', side_effect=TimeoutError('slow')) as request, \
                patch('builtins.open', mock_open()):
            for _ in range(3):
                self.assertEqual(bot.ask('build', '', ['Temple'], 'Temple')[2], 'rules')
        self.assertEqual(request.call_count, 2)
        self.assertGreater(bot.retry_after, 0)
        self.assertIn('cooling down', bot.last_result['why'])
        self.assertEqual(bot.status.call_args_list[0].args, ('thinking',))
        self.assertEqual(bot.status.call_args_list[-1].args, ('playing',))
        self.assertEqual(request.call_args.kwargs['timeout'], 20)

    def test_real_veteran_panel(self):
        info = UnitInfo(screen('veteran_unit').panel_lines())
        self.assertTrue(info.valid)
        self.assertEqual(info.type, 'Phalanx')
        self.assertEqual(info.moves, '1')
        self.assertEqual(info.lines[3], 'Brundisium')
        self.assertIn('Plains', info.terrain)

    def test_cuda_failure_retries_on_cpu_and_keeps_setting(self):
        bot = brain.Brain('test')
        failed = urllib.error.HTTPError('local', 500, 'failed', {},
                                       io.BytesIO(b'{"error":"CUDA initialization failed"}'))
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.read.return_value = json.dumps({'message': {'content':
            json.dumps({'choice': 'Temple'})}}).encode()
        with patch('brain.urllib.request.urlopen', side_effect=[failed, response, response]) as post, \
                patch('builtins.open', mock_open()):
            self.assertEqual(bot.ask('build', '', ['Temple'], 'Temple')[2], 'model')
            bot.ask('build', '', ['Temple'], 'Temple')
        self.assertTrue(bot.cpu_only)
        for call in post.call_args_list[1:]:
            self.assertEqual(json.loads(call.args[0].data)['options']['num_gpu'], 0)

    def bounty(self, escorted=False, civ=0):
        bot = Bot.__new__(Bot)
        bot.state = object()
        bot.route_blocks = lambda s, me: {(2, 1)}
        unit = dict(id=1, type='Legion', x=1, y=1, attack=3)
        target = dict(civ=civ, type='Diplomat', x=2, y=1, defence=0)
        units = [target]
        if escorted:
            units.append(dict(civ=0, type='Legion', x=2, y=1, defence=1))
        s = SimpleNamespace(units=lambda: units, cities=lambda: [])
        world = SimpleNamespace(is_land=lambda x, y: True)
        with patch('civbot.terrain.read_map', return_value=world):
            return bot.barbarian_diplomat_step(s, 1, unit)

    def test_attacks_barbarian_diplomat(self):
        self.assertEqual(self.bounty(), (1, 0))

    def test_does_not_chase_escorted_or_foreign_diplomat(self):
        self.assertIsNone(self.bounty(escorted=True))
        self.assertIsNone(self.bounty(civ=2))

    def test_required_garrison_does_not_chase_bounty(self):
        bot, state, info = ScoutTests().setup_city(1)
        bot.barbarian_diplomat_step = Mock(return_value=(1, 0))
        self.assertEqual(bot.military_plan(info, (7, 5), {(7, 5)}, None), ['f'])
        bot.barbarian_diplomat_step.assert_not_called()

    def test_spare_garrison_prioritises_bounty(self):
        bot, state, info = ScoutTests().setup_city(3)
        bot.barbarian_diplomat_step = Mock(return_value=(1, 0))
        self.assertEqual(bot.military_plan(info, (7, 5), {(7, 5)}, None), ['kp6'])
