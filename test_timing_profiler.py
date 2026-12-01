import unittest
from timing_profiler import Profiler


class TimingTests(unittest.TestCase):
    def test_ocr_labels_record_call_site_without_changing_return_value(self):
        p=Profiler();fn=p.wrap(lambda:42,'ocr','read')
        self.assertEqual(fn(),42)
        self.assertIn('test_timing_profiler.py',p.report()['calls'][0]['name'])
    def test_instrumentation_hooks_are_restored_after_failure(self):
        import time,winio,civbot
        from timing_profiler import instrument
        originals=(time.sleep,winio.capture,civbot.Bot.step)
        with self.assertRaises(ValueError):
            with instrument(Profiler()):raise ValueError('fixture')
        self.assertEqual((time.sleep,winio.capture,civbot.Bot.step),originals)
    def test_nested_categories_partition_time_without_double_counting(self):
        p=Profiler(clock=iter([0,1,4,6]).__next__)
        with p.scope('planning','outer'):
            with p.scope('sleep','inner'):pass
        r=p.report()
        self.assertEqual(r['accounted_seconds'],6)
        self.assertEqual(r['exclusive_categories'],dict(planning=3,sleep=3))
        outer=next(c for c in r['calls'] if c['name']=='outer')
        self.assertEqual(outer['inclusive_seconds'],6)

    def test_exceptions_are_counted_and_stack_is_restored(self):
        p=Profiler(clock=iter([0,2]).__next__)
        with self.assertRaises(ValueError):
            with p.scope('ocr','broken'):raise ValueError('fixture')
        self.assertEqual(p.report()['accounted_seconds'],2)
        self.assertEqual(p.stack,[])

    def test_same_category_recursion_and_phases(self):
        p=Profiler(clock=iter([0,1,3,5,6,8]).__next__)
        with p.scope('ocr','outer'):
            with p.scope('ocr','inner'):pass
        p.phase='play'
        with p.scope('memory','snap'):pass
        r=p.report()
        self.assertEqual(r['exclusive_categories']['ocr'],5)
        self.assertEqual(r['phases']['play']['memory'],2)


if __name__=='__main__':unittest.main()
