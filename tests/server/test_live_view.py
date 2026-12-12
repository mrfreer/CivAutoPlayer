import importlib.util,json,os,struct,tempfile,threading,time,unittest
from pathlib import Path
from unittest.mock import patch
from urllib.request import urlopen
from urllib.error import HTTPError
from PIL import Image
import io
import live_view,telemetry_server

REPO_ROOT = Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('live_capture',REPO_ROOT/'deploy/digitalocean/live_capture.py')
capture=importlib.util.module_from_spec(spec);spec.loader.exec_module(capture)

class LiveViewTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir=REPO_ROOT/'build');self.root=Path(self.temp.name)
        self.env=patch.dict(os.environ,CIV_LIVE_DIRECTORY=str(self.root));self.env.start()
    def tearDown(self):self.env.stop();self.temp.cleanup()
    def publish(self,stamp=None,**extra):
        stamp=time.time() if stamp is None else stamp
        frame=io.BytesIO();Image.new('RGB',(2,1),'red').save(frame,format='PNG')
        path=self.root/'latest.png';path.write_bytes(frame.getvalue());os.utime(path,(stamp,stamp))
        status=dict(available=True,captured_at=stamp,progress=dict(turns=42,year='2000 BC',secret='hidden',output='/private/path'));status.update(extra)
        (self.root/'status.json').write_text(json.dumps(status));return frame.getvalue()
    def test_missing_stale_future_and_stopped_feeds_are_unavailable(self):
        self.assertFalse(live_view.status()['available'])
        for stamp in (time.time()-30,time.time()+60):
            self.publish(stamp);self.assertFalse(live_view.status()['available']);self.assertIsNone(live_view.frame())
        self.publish(available=False);self.assertFalse(live_view.status()['available'])
    def test_status_only_exposes_public_progress_and_frame_is_png(self):
        data=self.publish();status=live_view.status()
        self.assertTrue(status['available']);self.assertEqual(status['progress'],dict(turns=42,year='2000 BC'))
        self.assertEqual(live_view.frame(),data)
    def test_bad_or_oversized_metadata_does_not_break_feed(self):
        self.publish(progress=[]);self.assertFalse(live_view.status()['available'])
        (self.root/'status.json').write_bytes(b' '*8193);self.assertFalse(live_view.status()['available'])
    def test_science_feed_labels_current_worker_without_relabeling_legacy_frames(self):
        self.publish(profile='science')
        self.assertEqual(live_view.status()['profile'], 'Science first')
        self.publish(profile='balanced')
        self.assertEqual(live_view.status()['profile'], 'Balanced')
    def test_offline_disk_pause_is_explained_without_exposing_private_details(self):
        self.publish(available=False,checked_at=time.time(),
                     progress={'phase':'paused: low disk space','output':'/private/path'},message='secret')
        status=live_view.status()
        self.assertFalse(status['available'])
        self.assertIn('low on disk space',status['message'])
        self.assertNotIn('secret',json.dumps(status))
        self.assertNotIn('/private/path',json.dumps(status))
        self.publish(available=False,checked_at=time.time()-60,progress={'phase':'paused: low disk space'})
        self.assertNotIn('low on disk space',live_view.status()['message'])
    def test_invalid_or_oversized_frame_is_not_served(self):
        self.publish();(self.root/'latest.png').write_bytes(b'not a png at all');self.assertIsNone(live_view.frame())
        (self.root/'latest.png').write_bytes(b'x'*(2*1024*1024+1));self.assertFalse(live_view.status()['available'])
    def test_xwd_converter_handles_padded_little_endian_pixels(self):
        header=[100,7,2,24,2,1,0,0,32,0,32,32,8,4,0xff0000,0xff00,0xff,8,256,0,2,1,0,0,0]
        png=capture.xwd_png(struct.pack('>25I',*header)+bytes((0,0,255,0,255,0,0,0)))
        img=Image.open(io.BytesIO(png));self.assertEqual(list(img.getdata()),[(255,0,0),(0,0,255)])
        with self.assertRaises(ValueError):capture.xwd_png(b'invalid')
    def test_http_watch_is_public_but_admin_controls_stay_private(self):
        database=self.root/'collector.sqlite';telemetry_server.initialize(database)
        http=telemetry_server.serve(database,port=0);thread=threading.Thread(target=http.serve_forever,daemon=True);thread.start()
        base=f'http://127.0.0.1:{http.server_port}'
        try:
            self.publish()
            with urlopen(base+'/watch') as response:self.assertIn(b'Pause viewing',response.read())
            with urlopen(base+'/api/v1/live') as response:self.assertTrue(json.load(response)['available'])
            with urlopen(base+'/api/v1/live/frame?t=123') as response:
                self.assertEqual(response.headers['Content-Type'],'image/png');self.assertEqual(response.headers['Cache-Control'],'no-store')
            self.publish(time.time()-30)
            with self.assertRaises(HTTPError) as stale:urlopen(base+'/api/v1/live/frame')
            self.assertEqual(stale.exception.code,503)
            with self.assertRaises(HTTPError) as private:urlopen(base+'/api/v1/remote-worker')
            self.assertEqual(private.exception.code,401)
        finally:http.shutdown();http.server_close();thread.join()

if __name__=='__main__':unittest.main()
