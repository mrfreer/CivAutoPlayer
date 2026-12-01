import io,json,hashlib,tarfile
from pathlib import Path
import tempfile,unittest
from unittest.mock import patch
import telemetry_server as server
import telemetry_uploader as client
import summary_storage
import server_archive
from deploy.digitalocean import archive_export
import test_telemetry


class SummaryTests(unittest.TestCase):
    setUp=test_telemetry.TelemetryTests.setUp
    tearDown=test_telemetry.TelemetryTests.tearDown
    body=test_telemetry.TelemetryTests.body
    send=test_telemetry.TelemetryTests.send

    def test_final_summary_conflicts_and_public_identity_exclusion(self):
        body=dict(self.body([],self.summary),progress=dict(sequence=299,type='run_finished'))
        self.assertTrue(client.post(self.url+'/api/v1/summary',self.tokens['pc-a'],body)['accepted'])
        from urllib.error import HTTPError
        with self.assertRaises(HTTPError):
            client.post(self.url+'/api/v1/summary',self.tokens['pc-a'],dict(body,summary=dict(self.summary,max_cities=99)))
        public=server.public_summary(self.db)
        self.assertNotIn('pc-a',json.dumps(public));self.assertNotIn('test-run',json.dumps(public))
    def test_summary_upload_has_no_detailed_observations(self):
        folder=self.root/'episode';folder.mkdir()
        self.rows[0]['observation']={'private_detail':'never store this'}
        (folder/'metadata.json').write_text(json.dumps(self.meta))
        (folder/'events.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in self.rows))
        (folder/'summary.json').write_text(json.dumps(self.summary))
        checkpoint={}
        self.assertEqual(client.upload_summary(folder,self.url,self.tokens['pc-a'],checkpoint),1)
        self.assertTrue(checkpoint['summary_finished'])
        with server.connect(self.db) as db:
            rows=db.execute('SELECT payload FROM events').fetchall()
            self.assertEqual(len(rows),1)
            self.assertNotIn('private_detail',server.event_json(rows[0][0]))
        self.assertEqual(server.dashboard(self.db)['runs'][0]['summary'],self.summary)

    def test_summary_mode_accepts_legacy_without_retaining_raw(self):
        self.rows[0]['observation']={'private':'raw observation'}
        with patch.dict('os.environ',{'TELEMETRY_SUMMARIES_ONLY':'1'}):
            self.send(self.body());self.send(self.body())
        with server.connect(self.db) as db:
            rows=db.execute('SELECT payload FROM events').fetchall()
            self.assertEqual(len(rows),1)
            self.assertNotIn('observation":{',server.event_json(rows[0][0]))

    def test_slim_copy_preserves_dashboard_and_credentials(self):
        self.meta['comparison']={'kind':'aa_smoke'}
        rows=[dict(self.rows[0],type='comparison_start_verified',state_sha256='matching'),dict(self.rows[1],type='run_finished')]
        self.send(self.body(rows,self.summary))
        target=self.root/'summary.sqlite';summary_storage.create(self.db,target)
        self.assertEqual(server.dashboard(self.db)['runs'],server.dashboard(target)['runs'])
        with server.connect(target) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM workers').fetchone()[0],3)

    def test_local_only_marker_skips_summary_and_full_uploads(self):
        folder=self.root/'private';folder.mkdir()
        (folder/'TELEMETRY_LOCAL_ONLY').write_text('Keep local')
        (folder/'metadata.json').write_text('{}');(folder/'events.jsonl').write_text('{}\n')
        with patch.object(client,'upload_summary') as upload:
            client.sync([self.root],self.url,self.tokens['pc-a'],{},mode='summaries')
            upload.assert_not_called()


class ArchiveTests(unittest.TestCase):
    def test_raw_is_retained_when_website_summary_is_pending(self):
        with tempfile.TemporaryDirectory(dir='build') as root:
            root=Path(root);sessions=root/'sessions';exports=root/'exports'
            episode=sessions/'session/attempt-0001/episodes/run-1';episode.mkdir(parents=True)
            for name in ('metadata.json','summary.json','events.jsonl'):(episode/name).write_text('{}')
            with patch.object(archive_export,'ROOT',sessions),patch.object(archive_export,'EXPORT',exports),patch.object(archive_export,'summary_received',return_value=False):
                info=archive_export.pack('run-1')
                self.assertTrue(archive_export.acknowledge('run-1',info['sha256'])['pending_summary'])
                self.assertTrue((episode/'events.jsonl').exists())
    def test_server_prunes_only_verified_finalized_raw_files(self):
        with tempfile.TemporaryDirectory(dir='build') as root:
            root=Path(root);sessions=root/'sessions';exports=root/'exports'
            episode=sessions/'session/attempt-0001/episodes/run-1';episode.mkdir(parents=True)
            for name,text in [('metadata.json','{}'),('summary.json','{}'),('events.jsonl','original\n')]:
                (episode/name).write_text(text)
            with patch.object(archive_export,'ROOT',sessions),patch.object(archive_export,'EXPORT',exports),patch.object(archive_export,'summary_received',return_value=True):
                info=archive_export.pack('run-1')
                (episode/'events.jsonl').write_text('changed\n')
                with self.assertRaises(ValueError):archive_export.acknowledge('run-1',info['sha256'])
                self.assertTrue((episode/'events.jsonl').exists())
                (episode/'events.jsonl').write_text('original\n')
                archive_export.acknowledge('run-1',info['sha256'])
                self.assertFalse((episode/'events.jsonl').exists())
                self.assertTrue((episode/'summary.json').exists())
                self.assertTrue((episode/'metadata.json').exists())

    def test_verify_extract_rejects_traversal_and_corruption(self):
        with tempfile.TemporaryDirectory(dir='build') as root:
            root=Path(root);p=root/'sample.tar.gz';data=b'original game record'
            manifest={'run_id':'sample','files':{'events.jsonl':{'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data)}}}
            with tarfile.open(p,'w:gz') as a:
                for name,content in [('events.jsonl',data),('archive-manifest.json',json.dumps(manifest).encode())]:
                    member=tarfile.TarInfo(name);member.size=len(content);a.addfile(member,io.BytesIO(content))
            digest=hashlib.sha256(p.read_bytes()).hexdigest()
            server_archive.verify_extract(p,root/'output',digest)
            self.assertEqual((root/'output/events.jsonl').read_bytes(),data)
            with self.assertRaises(ValueError):server_archive.verify_extract(p,root/'other','0'*64)
            with tarfile.open(p,'w:gz') as a:
                member=tarfile.TarInfo('../escape');member.size=1;a.addfile(member,io.BytesIO(b'x'))
            with self.assertRaises(ValueError):server_archive.verify_extract(p,root/'output',hashlib.sha256(p.read_bytes()).hexdigest())
