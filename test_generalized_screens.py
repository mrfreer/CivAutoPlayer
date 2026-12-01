import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from PIL import Image
import diplomacy
import scene_recognition
import outcomes
import batch
from civbot import Bot, BotStop, Frame
from test_menus import screen


def selected_row(frame, row):
    """Move only the yellow fill; keep every word and bullet unchanged."""
    img = frame.img.copy()
    rows = diplomacy.options(frame)
    colors = {(166, 154, 0): (239, 239, 195),
              (219, 219, 166): (227, 223, 170)}
    px = img.load()
    for y in range(rows[0], rows[-1] + 8):
        for x in range(40, 290):
            px[x, y] = colors.get(px[x, y], px[x, y])
    reverse = {v: k for k, v in colors.items()}
    for y in range(rows[row], rows[row] + 8):
        for x in range(40, 290):
            px[x, y] = reverse.get(px[x, y], px[x, y])
    return Frame(img)


class GeneralizedScreenTests(unittest.TestCase):
    def test_all_observed_dialog_variants_and_unseen_palette_shift(self):
        for i in (1, 3, 5, 6, 7, 8, 9, 10, 12):
            original = screen(f'longrun_worker_{i}')
            shifted = Frame(original.img.point(lambda value: max(0, value - 8)))
            for frame in (original, shifted):
                with self.subTest(worker=i, shifted=frame is shifted):
                    self.assertTrue(frame.is_diplomacy())
                    if i in (5, 6, 8, 9):
                        self.assertEqual(diplomacy.highlighted(frame, diplomacy.options(frame)), 0)

    def test_portraits_do_not_define_the_dialog(self):
        frame = screen('longrun_worker_10')
        frame.img.paste((43, 55, 80), (0, 0, 320, 132))
        self.assertTrue(frame.is_diplomacy())

    def test_paper_without_rules_and_rails_is_not_a_dialog(self):
        for color in ((239, 239, 195), (195, 162, 121), (128, 128, 128)):
            self.assertFalse(Frame(Image.new('RGB', (320, 200), color)).is_diplomacy())
        for name in ('longrun_worker_2', 'newspaper_government', 'quiz_failure', 'production'):
            self.assertFalse(screen(name).is_diplomacy(), name)

    def test_highlight_is_relative_and_ambiguous_selection_is_rejected(self):
        base = screen('longrun_worker_5')
        signature = diplomacy.signature(base)
        for i in range(3):
            frame = selected_row(base, i)
            rows = diplomacy.options(frame)
            self.assertEqual(diplomacy.highlighted(frame, rows), i)
            self.assertEqual(diplomacy.signature(frame), signature)
        blank = selected_row(base, 0)
        blank.img.paste((239, 239, 195), (40, 151, 48, 175))
        self.assertIsNone(diplomacy.highlighted(blank, [151, 159, 167]))

    def test_last_answer_highlight_does_not_contaminate_paper_estimate(self):
        base = screen('diplomacy_yellow')
        for i in range(2):
            frame = selected_row(base, i)
            self.assertEqual(diplomacy.highlighted(frame, diplomacy.options(frame)), i)

    def test_red_narration_progress_is_not_an_empty_black_hash(self):
        a, b = screen('longrun_worker_1'), screen('longrun_worker_12')
        self.assertNotEqual(diplomacy.signature(a), diplomacy.signature(b))
        guard = diplomacy.ProgressGuard()
        self.assertTrue(guard.allow(diplomacy.signature(a)))
        self.assertTrue(guard.allow(diplomacy.signature(a)))
        self.assertTrue(guard.allow(diplomacy.signature(b)))
        recolored = Frame(a.img.copy())
        px = recolored.px
        for y in range(140, 194):
            for x in range(49, 290):
                if px[x, y] == (97, 4, 4):
                    px[x, y] = (0, 0, 0)
        self.assertEqual(diplomacy.signature(a), diplomacy.signature(recolored))

    def test_selection_waits_for_confirmed_highlight_before_enter(self):
        target = screen('longrun_worker_5')
        before = selected_row(target, 1)
        bot = Bot.__new__(Bot)
        bot.diplo_before = object()
        bot.diplo_shots, bot.diplo_answers = [], []
        bot.diplomacy_guard = diplomacy.ProgressGuard()
        bot.snapshot = Mock(return_value='choice.png')
        bot.press = Mock()
        bot.grab = Mock(side_effect=[before, before, target,
                                    SimpleNamespace(is_diplomacy=lambda: False)])
        with patch('civbot.time.sleep'):
            self.assertTrue(bot.handle_diplomacy(before))
        self.assertEqual([call.args[0] for call in bot.press.call_args_list], ['up', 'enter'])

    def test_dialog_wait_ignores_portrait_animation(self):
        original = screen('longrun_worker_1')
        animated = Frame(original.img.copy())
        animated.img.paste((0, 0, 0), (0, 0, 320, 132))
        bot = Bot.__new__(Bot)
        bot.grab = Mock(side_effect=[animated, screen('longrun_worker_12')])
        with patch('civbot.time.sleep'):
            self.assertTrue(bot.wait_change(original))
        self.assertEqual(bot.grab.call_count, 2)

    def test_epilogue_matches_art_not_the_changing_narration(self):
        for i in (2, 4, 11):
            frame = screen(f'longrun_worker_{i}')
            self.assertIsNotNone(scene_recognition.ending(frame))
            frame.img.paste((0, 0, 0), (0, 0, 320, 40))
            self.assertIsNotNone(scene_recognition.ending(frame))
            frame.img.paste((235, 235, 235), (0, 40, 160, 120))
            self.assertIsNone(scene_recognition.ending(frame))
        with patch('scene_recognition.artwork', return_value=None):
            self.assertIsNone(scene_recognition.ending(screen('longrun_worker_2')))

    def test_epilogue_requires_repeat_observation_and_has_no_confirmation_key(self):
        bot = Bot.__new__(Bot)
        bot.recorder = Mock()
        bot.press, bot.snapshot = Mock(), Mock()
        frame = screen('longrun_worker_2')
        with patch('civbot.time.monotonic', side_effect=[10, 11.1]), patch('civbot.time.sleep'):
            bot.handle_fullscreen(frame)
            bot.snapshot.assert_not_called()
            with self.assertRaises(BotStop) as raised:
                bot.handle_fullscreen(frame)
        self.assertEqual(raised.exception.reason, 'defeat')
        bot.press.assert_not_called()
        summary = {'reason': 'defeat', 'defeat_evidence': bot.recorder.visual_defeat_evidence}
        summary['outcome'] = outcomes.classify({}, summary)
        self.assertEqual(summary['outcome']['outcome'], 'confirmed_defeat')
        self.assertEqual(batch.classify(summary), 'defeat')
        self.assertEqual(batch.classify(summary, 'watchdog_stall'), 'technical_failure')
        self.assertNotEqual(outcomes.classify({}, {'reason': 'game_ended'})['outcome'],
                            'unconfirmed_game_end')
