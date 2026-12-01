import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch
import archive_now
import server_archive


class ArchiveButtonTests(unittest.TestCase):
    def test_button_requests_sync_and_never_interprets_uri_arguments(self):
        with tempfile.TemporaryDirectory(dir='build') as folder:
            folder=Path(folder)
            result=SimpleNamespace(returncode=0,check_returncode=Mock())
            with patch.object(archive_now,'BASE',folder),patch.object(archive_now.subprocess,'run',return_value=result) as launch:
                with patch('sys.argv',['archive_now.py','civautoplayer-archive://anything?command=untrusted']):
                    archive_now.request_sync()
            request=json.loads((folder/'telemetry/server-archive/sync-request.json').read_text())
            self.assertEqual(request['source'],'website_button')
            self.assertNotIn('untrusted',str(launch.call_args))
            self.assertEqual(launch.call_args.args[0][-1],str(folder/'Start Server Archive.ps1'))

    def test_request_during_download_triggers_next_check_without_waiting(self):
        with tempfile.TemporaryDirectory(dir='build') as folder:
            folder=Path(folder);checks=[]
            def sync(root):
                checks.append(root)
                if len(checks)==2:raise KeyboardInterrupt()
                (root/'sync-request.json').write_text('{}')
                return dict(downloaded_games=0)
            with patch('sys.argv',['server_archive.py','--watch','--root',str(folder)]):
                with patch.object(server_archive,'sync',side_effect=sync),patch.object(server_archive.time,'sleep') as sleep:
                    with self.assertRaises(KeyboardInterrupt):server_archive.main()
                    sleep.assert_not_called()
            self.assertEqual(len(checks),2)


if __name__=='__main__':unittest.main()
