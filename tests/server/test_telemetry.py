import json
import gzip
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request,urlopen
import telemetry_server as server
import telemetry_uploader as client
import telemetry_storage


REPO_ROOT = Path(__file__).resolve().parents[2]


class TelemetryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir=REPO_ROOT/'build');self.root=Path(self.temp.name)
        self.db=self.root/'collector.sqlite';server.initialize(self.db)
        self.tokens={}
        for who,role in [('pc-a','worker'),('pc-b','worker'),('operator','admin')]:
            target=self.root/(who+'.json');server.provision(self.db,who,role,target)
            self.tokens[who]=client.read(target)['token']
        self.http=server.serve(self.db,port=0)
        self.thread=threading.Thread(target=self.http.serve_forever,daemon=True);self.thread.start()
        self.url=f'http://127.0.0.1:{self.http.server_port}'
        self.meta=dict(run_id='test-run',bot_profile='balanced',split='eval',code=dict(id='frozen'))
        self.rows=[dict(run_id='test-run',sequence=i,type='observation',turn=i) for i in range(300)]
        self.rows[-1]['type']='run_finished'
        self.summary=dict(run_id='test-run',completed_turns=299,max_cities=3,wall_seconds=50,
                          reason='turn_limit',outcome=dict(outcome='survived_horizon'))

    def tearDown(self):
        self.http.shutdown();self.http.server_close();self.thread.join();self.temp.cleanup()

    def body(self,rows=None,summary=None):
        return dict(run_id='test-run',metadata=self.meta,events=self.rows[:2] if rows is None else rows,summary=summary)

    def send(self,body,who='pc-a'):
        return client.post(self.url+'/api/v1/ingest',self.tokens[who],body)

    def test_research_page_links_to_authenticated_live_results(self):
        with urlopen(self.url+'/research') as response:
            page=response.read().decode()
            self.assertIn('What the controlled tests are showing',page)
            self.assertIn('/api/v1/dashboard',page)
            self.assertIn('A/A check',page)
        with self.assertRaises(HTTPError) as error:urlopen(self.url+'/api/v1/dashboard')
        self.assertEqual(error.exception.code,401)

    def test_dashboard_preserves_paired_identity_and_verification(self):
        comparison=dict(kind='aa_smoke',experiment_id='paired-test',start_id='start-01',replica='A')
        self.meta['comparison']=comparison
        event=dict(self.rows[0],type='comparison_start_verified',state_sha256='loaded-state')
        self.send(self.body([event]))
        run=server.dashboard(self.db)['runs'][0]
        self.assertEqual(run['comparison'],comparison)
        self.assertEqual(run['comparison_state_sha256'],'loaded-state')

    def test_lossless_compression_mixed_legacy_rows_and_retries(self):
        self.rows[0]['observation']={'cities':[{'name':'Rome','size':3}]*100}
        self.send(self.body())
        with server.connect(self.db) as db:
            packed=db.execute('SELECT payload FROM events WHERE sequence=0').fetchone()[0]
            self.assertIsInstance(packed,bytes)
            self.assertEqual(json.loads(server.event_json(packed)),self.rows[0])
            db.execute('UPDATE events SET payload=? WHERE sequence=0',(server.encoded(self.rows[0]),))
        self.send(self.body())  # retries also work with historical TEXT rows
        target=self.root/'compact.sqlite'
        report=telemetry_storage.compact(self.db,target)
        self.assertEqual(report['counts']['events'],2)
        self.assertEqual(telemetry_storage.fingerprint(self.db),telemetry_storage.fingerprint(target))
        self.assertEqual(server.dashboard(self.db)['runs'],server.dashboard(target)['runs'])
        with self.assertRaises(ValueError):telemetry_storage.compact(self.db,target)

    def test_compressed_comparison_evidence_and_finalization(self):
        self.meta['comparison']={'kind':'aa_smoke'}
        rows=[dict(self.rows[0],type='comparison_start_verified',state_sha256='same-start',padding='x'*2000),
              dict(self.rows[1],type='run_finished',padding='y'*2000)]
        self.send(self.body(rows,self.summary))
        self.send(self.body(rows,self.summary))
        self.assertEqual(server.dashboard(self.db)['runs'][0]['comparison_state_sha256'],'same-start')

    def test_gzip_limits_and_plain_client_compatibility(self):
        for data,coding,expected in [(gzip.compress(b'x'*(server.MAX_BODY+1)),'gzip',413),
                                     (b'broken','gzip',400),(b'{}','br',415)]:
            req=Request(self.url+'/api/v1/ingest',data=data,
                headers={'Authorization':'Bearer '+self.tokens['pc-a'],'Content-Encoding':coding})
            with self.assertRaises(HTTPError) as error:urlopen(req)
            self.assertEqual(error.exception.code,expected)
        req=Request(self.url+'/api/v1/ingest',data=json.dumps(self.body()).encode(),
            headers={'Authorization':'Bearer '+self.tokens['pc-a']})
        with urlopen(req) as response:self.assertTrue(json.load(response)['accepted'])

    def test_full_collector_stops_sweep_and_preserves_queue(self):
        for name in ('episode-a','episode-b'):
            folder=self.root/name;folder.mkdir()
            (folder/'metadata.json').write_text('{}')
            (folder/'events.jsonl').write_text('{}\n')
        state={}
        with patch.object(client,'upload_episode',side_effect=HTTPError(self.url,507,'full',{},None)) as upload:
            with patch.object(client,'post',return_value={'accepted':True}):
                result=client.sync([self.root],self.url,'test-token',state)
        self.assertEqual(upload.call_count,1)
        self.assertEqual(result['errors'][0]['status'],507)
        self.assertFalse(any(c.get('finished') for c in state.values()))

    def test_streamed_backup_restores_every_record_and_rejects_damage(self):
        self.rows[0]['padding']='repeat data '*500
        self.send(self.body())
        archive=self.root/'snapshot.jsonl.gz'
        expected=telemetry_storage.fingerprint(self.db)
        self.assertEqual(telemetry_storage.archive_database(self.db,archive,reserve_bytes=0),expected)
        restored=self.root/'restored.sqlite'
        self.assertEqual(telemetry_storage.restore_archive(archive,restored),expected)
        self.assertEqual(server.dashboard(self.db)['runs'],server.dashboard(restored)['runs'])
        with self.assertRaises(ValueError):telemetry_storage.restore_archive(archive,restored)
        damaged=self.root/'damaged.jsonl.gz'
        content=gzip.decompress(archive.read_bytes()).replace(b'repeat data',b'changed data',1)
        damaged.write_bytes(gzip.compress(content))
        with self.assertRaises(ValueError):telemetry_storage.read_archive(damaged)

    def test_remote_control_requires_admin_and_boolean(self):
        target=self.url+'/api/v1/remote-worker'
        for token in ('wrong',self.tokens['pc-a']):
            with self.assertRaises(HTTPError) as error:client.post(target,token,dict(enabled=True))
            self.assertEqual(error.exception.code,401)
        for body in (dict(enabled='yes'),dict(enabled=1),dict(enabled=True,command='other')):
            with self.assertRaises(HTTPError) as error:client.post(target,self.tokens['operator'],body)
            self.assertEqual(error.exception.code,400)
        def fake(handler,command):handler.respond(200,dict(command=command))
        with patch.object(server.Handler,'remote_control',fake):
            self.assertEqual(client.post(target,self.tokens['operator'],dict(enabled=True))['command'],'on')
            self.assertEqual(client.post(target,self.tokens['operator'],dict(enabled=False))['command'],'off')

    def test_authenticated_idempotent_upload_and_isolation(self):
        self.send(self.body());self.send(self.body());self.send(self.body(),'pc-b')
        with server.connect(self.db) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM events').fetchone()[0],4)
        with self.assertRaises(HTTPError) as e:client.post(self.url+'/api/v1/ingest','wrong',self.body())
        self.assertEqual(e.exception.code,401)
        with self.assertRaises(HTTPError):self.send(self.body(),'operator')

    def test_gaps_conflicts_and_bad_summary_roll_back(self):
        self.send(self.body())
        for body in [self.body([dict(self.rows[0],turn=99)]),self.body([self.rows[5]]),
                     self.body([],self.summary),self.body([dict(self.rows[2],run_id='other')])]:
            with self.assertRaises(HTTPError) as e:self.send(body)
            self.assertEqual(e.exception.code,400)
        with server.connect(self.db) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM events').fetchone()[0],2)

    def test_revoke_and_admin_dashboard(self):
        self.send(self.body())
        req=Request(self.url+'/api/v1/dashboard',headers={'Authorization':'Bearer '+self.tokens['operator']})
        with urlopen(req) as response:self.assertEqual(len(json.load(response)['runs']),1)
        with self.assertRaises(HTTPError):urlopen(Request(self.url+'/api/v1/dashboard',headers={'Authorization':'Bearer '+self.tokens['pc-a']}))
        with server.connect(self.db) as db:db.execute("UPDATE workers SET revoked=1 WHERE id='pc-a'")
        with self.assertRaises(HTTPError):self.send(self.body())

    def test_uploader_chunking_resume_and_delayed_summary(self):
        folder=self.root/'episode';folder.mkdir()
        (folder/'metadata.json').write_text(json.dumps(self.meta))
        events=folder/'events.jsonl'
        events.write_text(''.join(json.dumps(r)+'\n' for r in self.rows))
        checkpoint={}
        self.assertEqual(client.upload_episode(folder,self.url,self.tokens['pc-a'],checkpoint),300)
        self.assertFalse(checkpoint['finished'])
        (folder/'summary.json').write_text(json.dumps(self.summary))
        client.upload_episode(folder,self.url,self.tokens['pc-a'],checkpoint)
        self.assertTrue(checkpoint['finished'])
        # Lost local acknowledgements can replay all records without duplication.
        client.upload_episode(folder,self.url,self.tokens['pc-a'],{})
        with server.connect(self.db) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM events').fetchone()[0],300)
            self.assertEqual(json.loads(db.execute('SELECT summary FROM runs').fetchone()[0]),self.summary)

    def test_partial_line_is_not_acknowledged(self):
        folder=self.root/'episode';folder.mkdir()
        (folder/'metadata.json').write_text(json.dumps(self.meta))
        (folder/'events.jsonl').write_text(json.dumps(self.rows[0])+'\n'+json.dumps(self.rows[1])[:20])
        checkpoint={};client.upload_episode(folder,self.url,self.tokens['pc-a'],checkpoint)
        with server.connect(self.db) as db:self.assertEqual(db.execute('SELECT COUNT(*) FROM events').fetchone()[0],1)
        self.assertEqual(checkpoint['offset'],len((folder/'events.jsonl').read_bytes().splitlines(keepends=True)[0]))

    def test_remote_http_and_oversized_upload_rejected(self):
        with self.assertRaises(ValueError):client.endpoint('http://example.com')
        self.assertEqual(client.endpoint('https://example.com/'),'https://example.com')
        req=Request(self.url+'/api/v1/ingest',data=b'x'*(server.MAX_BODY+1),
                    headers={'Authorization':'Bearer '+self.tokens['pc-a']})
        with self.assertRaises(HTTPError) as e:urlopen(req)
        self.assertEqual(e.exception.code,413)

    def test_database_cap_preserves_queue_without_writes(self):
        with patch.dict('os.environ',{'TELEMETRY_MAX_DATABASE_MB':'0'}):
            with self.assertRaises(HTTPError) as e:self.send(self.body())
            self.assertEqual(e.exception.code,507)
        with server.connect(self.db) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM events').fetchone()[0],0)

    def test_one_time_enrollment_and_role_isolation(self):
        issued=client.post(self.url+'/api/v1/enrollment',self.tokens['operator'],dict(worker_id='office-01'))
        credential=client.post(self.url+'/api/v1/enroll',issued['enrollment_code'],{})
        self.assertEqual(credential['worker_id'],'office-01')
        self.assertEqual(credential['role'],'worker')
        client.post(self.url+'/api/v1/heartbeat',credential['token'],{})
        with self.assertRaises(HTTPError):client.post(self.url+'/api/v1/enroll',issued['enrollment_code'],{})
        with self.assertRaises(HTTPError):client.post(self.url+'/api/v1/enrollment',credential['token'],dict(worker_id='other'))

    def test_expired_code_and_conflicting_name(self):
        with self.assertRaises(ValueError):server.enrollment(self.db,'pc-a')
        code=server.enrollment(self.db,'expired')['enrollment_code']
        with server.connect(self.db) as db:db.execute('UPDATE enrollments SET expires=0')
        with self.assertRaises(ValueError):server.redeem(self.db,code)

    def test_package_is_admin_only_and_streamed_exactly(self):
        archive=self.root/'package.zip';archive.write_bytes(b'test package bytes')
        with patch.dict('os.environ',{'TELEMETRY_PACKAGE_PATH':str(archive)}):
            with self.assertRaises(HTTPError):urlopen(self.url+'/api/v1/package')
            with self.assertRaises(HTTPError):urlopen(Request(self.url+'/api/v1/package',headers={'Authorization':'Bearer '+self.tokens['pc-a']}))
            req=Request(self.url+'/api/v1/package',headers={'Authorization':'Bearer '+self.tokens['operator']})
            with urlopen(req) as r:
                self.assertEqual(r.read(),archive.read_bytes())
                self.assertEqual(r.headers['Content-Type'],'application/zip')


if __name__=='__main__':unittest.main()
