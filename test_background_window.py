import unittest
from unittest.mock import patch
from PIL import Image
import background_window
import winio


class BackgroundInputTests(unittest.TestCase):
    def test_extended_and_keypad_are_distinct_and_target_bound(self):
        for key, extended in [('up', True), ('kp8', False)]:
            with self.subTest(key=key), patch.object(winio, 'BACKGROUND', True), \
                    patch.object(winio, 'TARGET_HWND', 123), patch.object(winio, 'ready', return_value=True), \
                    patch.object(background_window.u, 'PostMessageW', return_value=1) as post, \
                    patch.object(winio.time, 'sleep'), patch.object(winio, '_send') as global_input:
                winio.key(key)
                self.assertEqual([call.args[0] for call in post.call_args_list], [123, 123])
                self.assertEqual(bool(post.call_args_list[0].args[3] & (1 << 24)), extended)
                self.assertEqual(post.call_args_list[1].args[3] & (3 << 30), 3 << 30)
                global_input.assert_not_called()

    def test_missing_target_refuses_background_input(self):
        with patch.object(winio, 'BACKGROUND', True), patch.object(winio, 'TARGET_HWND', None), \
                patch.object(background_window.u, 'PostMessageW') as post:
            with self.assertRaises(winio.NotFocused):
                winio.key('enter')
            post.assert_not_called()

    def test_capture_failure_never_falls_back_to_desktop(self):
        with patch.object(winio, 'BACKGROUND', True), \
                patch.object(background_window, 'capture', side_effect=RuntimeError('capture failed')), \
                patch.object(winio.ImageGrab, 'grab') as desktop:
            with self.assertRaises(RuntimeError):
                winio.capture(123)
            desktop.assert_not_called()

    def test_background_capture_preserves_game_pixels(self):
        with patch.object(winio, 'BACKGROUND', True), \
                patch.object(background_window, 'capture', return_value=Image.new('RGB', (640, 400), 'red')):
            image = winio.capture(123)
            self.assertEqual(image.size, (320, 200))
            self.assertEqual(image.getpixel((100, 100)), (255, 0, 0))

    def test_mouse_targets_only_requested_window(self):
        with patch.object(winio, 'BACKGROUND', True), patch.object(winio, 'ready', return_value=True), \
                patch.object(winio, 'client_rect', return_value=(0, 0, 640, 400)), \
                patch.object(background_window.u, 'PostMessageW', return_value=1) as post, \
                patch.object(winio.user32, 'SetCursorPos') as cursor, patch.object(winio.time, 'sleep'):
            winio.click(123, 100, 100)
            self.assertTrue(all(call.args[0] == 123 for call in post.call_args_list))
            self.assertEqual([call.args[1] for call in post.call_args_list[:3]], [0x200, 0x201, 0x202])
            cursor.assert_not_called()


if __name__ == '__main__':
    unittest.main()
