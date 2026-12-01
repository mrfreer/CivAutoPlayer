import tempfile
from pathlib import Path
import unittest
from tools.desktop_test import report


class DesktopReportTests(unittest.TestCase):
    def test_startup_failure_is_reported_without_fake_metrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            text = report({}, Path(tmp), 'Launch failed').read_text(encoding='utf-8')
            self.assertIn('Launch failed', text)
            self.assertIn('No game started', text)
            self.assertNotIn('cities: 0', text)

    def test_partial_game_keeps_error_and_marks_unknown_metrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / 'bot-error.log').write_text('Example traceback', encoding='utf-8')
            session = {'results': [{'directory': tmp, 'reason': 'stall_timeout',
                                   'outcome': 'technical_failure', 'completed_turns': 12}]}
            text = report(session, folder / 'report').read_text(encoding='utf-8')
            self.assertIn('stall_timeout', text)
            self.assertIn('Example traceback', text)
            self.assertIn('cities: unknown -> unknown', text)


if __name__ == '__main__':
    unittest.main()
