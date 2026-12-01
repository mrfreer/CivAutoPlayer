import os,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from PIL import Image
import hut_screen_audit

class ScreenAuditTests(unittest.TestCase):
    def test_opt_in_deduplicates_and_records_exact_detector_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            recorder=SimpleNamespace(directory=Path(tmp),event=Mock())
            bot=SimpleNamespace(recorder=recorder,turns_seen={1},moving_unit_id=4)
            frame=SimpleNamespace(img=Image.new('RGB',(320,200),'green'))
            with patch.dict(os.environ,{'CIV_HUT_SCREEN_AUDIT':'0'}):
                hut_screen_audit.record(bot,frame,(2,3),(0,0),set())
                recorder.event.assert_not_called()
            with patch.dict(os.environ,{'CIV_HUT_SCREEN_AUDIT':'1'}):
                for _ in range(2):hut_screen_audit.record(bot,frame,(2,3),(0,0),{(4,5)})
                recorder.event.assert_called_once()
                path=Path(recorder.event.call_args.kwargs['screenshot'])
                self.assertEqual(Image.open(path).tobytes(),frame.img.tobytes())
                self.assertEqual(recorder.event.call_args.kwargs['detected_world'],[(4,5)])
                bot.hut_audit_seen={str(i) for i in range(400)}
                hut_screen_audit.record(bot,frame,(2,3),(0,0),set())
                recorder.event.assert_called_once()

if __name__=='__main__':unittest.main()
