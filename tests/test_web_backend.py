"""API contracts, durable catalog and the privileged boundary (fixtures, not VM measurements)."""
import copy
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from unittest import mock

try:
    from fastapi.testclient import TestClient
    from backend.web.api import Settings, create_app
    WEB_AVAILABLE = True
except ModuleNotFoundError:
    WEB_AVAILABLE = False
from backend.web.common import ServiceError, digest, confined_file, validate_job, workload_config
from backend.web.results import artifact_file, tv3_data, comparison, workload_metrics
from backend.web.store import Catalog
from backend.web.worker import Worker, assert_release
from control.networkctl import check_expected_state
from topology.model import config_hash

ROOT = Path(__file__).resolve().parents[1]
TOKEN = 'test-contract-fixture-token-only-0123456789'
SESSION = '0' * 16


def config():
    return json.loads((ROOT / 'workload/configs/smoke-c1-a1.json').read_text())


def run_payload():
    return {'config_record_id': '1' * 32, 'config': config(), 'profile': 'A',
            'expected_session_id': SESSION, 'expected_network_config_hash': config_hash('A')}


class FakeWorker:
    """Contract fixture deliberately has no Mininet side effects."""
    def __init__(self):
        self.available = True
        self.calls = []
        self.jobs = {}
        self.events = []

    def call(self, action, **kw):
        self.calls.append((action, copy.deepcopy(kw)))
        if not self.available:
            raise ServiceError('worker_unavailable', 'fixture down', 503)
        if action == 'ping':
            return {'worker_id': 'fixture-worker'}
        if action == 'events':
            return {'worker_id': 'fixture-worker', 'events': [e for e in self.events if e['seq'] > kw['after']]}
        if action == 'submit':
            self.jobs.setdefault(kw['job_id'], kw)
            return kw
        if action == 'status':
            return {'available': False}
        return {}


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'db.sqlite'
        self.db = Catalog(self.path)

    def test_configs_are_immutable_versions(self):
        a = self.db.add_config(config())
        changed = config()
        changed['execution']['seed'] = 1
        b = self.db.add_config(changed)
        self.assertEqual((a['version'], b['version']), (1, 2))
        self.assertNotEqual(a['config_record_id'], b['config_record_id'])
        self.assertEqual(self.db.config(a['config_record_id']), a)
        self.assertEqual(Catalog(self.path).config(b['config_record_id']), b)

    def test_idempotency_and_cancel_survive_reopen(self):
        a, new = self.db.enqueue('run', run_payload(), 'same-key')
        self.assertTrue(new)
        b, new = self.db.enqueue('run', run_payload(), 'same-key')
        self.assertFalse(new)
        self.assertEqual(a, b)
        bad = run_payload()
        bad['profile'] = 'B'
        with self.assertRaises(ServiceError) as error:
            self.db.enqueue('run', bad, 'same-key')
        self.assertEqual(error.exception.code, 'idempotency_conflict')
        with self.assertRaises(ServiceError):
            self.db.enqueue('run', run_payload(), 'other-key')
        self.db.request_cancel(a['job_id'])
        self.assertTrue(Catalog(self.path).job(a['job_id'])['cancel_requested'])
        self.assertEqual([e['type'] for e in self.db.events()], ['queued', 'cancel_requested'])

    def test_concurrent_start_only_one_job(self):
        barrier = threading.Barrier(8)
        results, errors = [], []
        def enqueue():
            barrier.wait()
            try:
                results.append(self.db.enqueue('run', run_payload(), 'retry')[0]['job_id'])
            except Exception as error:
                errors.append(error)
        threads = [threading.Thread(target=enqueue) for _ in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(5)
        self.assertEqual(errors, [])
        self.assertEqual(len(results), 8)
        self.assertEqual(len(set(results)), 1)
        self.assertEqual(len(self.db.events()), 1)

    def test_projection_is_atomic_deduplicated_and_preserves_cancel(self):
        job, _ = self.db.enqueue('run', run_payload(), 'k')
        self.db.request_cancel(job['job_id'])
        updated = dict(job, state='running')
        event = {'seq': 1, 'type': 'running', 'job': updated}
        self.db.import_events('worker', [event])
        self.db.import_events('worker', [event])
        self.assertEqual(self.db.cursor('worker'), 1)
        self.assertEqual(len(self.db.events()), 3)
        self.assertTrue(self.db.job(job['job_id'])['cancel_requested'])
        bad = dict(event, seq=2, job=dict(updated, digest='wrong'))
        with self.assertRaises(ServiceError):
            self.db.import_events('worker', [bad])
        self.assertEqual(self.db.cursor('worker'), 1)
        self.assertEqual(self.db.job(job['job_id'])['state'], 'running')

    def test_snapshot_cursor_and_v0_migration_preserve_history(self):
        job, _ = self.db.enqueue('run', run_payload(), 'snapshot')
        snapshot, cursor = self.db.snapshot(kind='run')
        self.assertEqual(snapshot[0]['job_id'], job['job_id'])
        self.assertEqual(cursor, self.db.events()[-1]['sequence'])
        with sqlite3.connect(self.path) as db:
            db.execute('PRAGMA user_version=0')
        migrated = Catalog(self.path)
        self.assertEqual(migrated.job(job['job_id']), job)
        self.assertEqual(migrated.snapshot_cursor(), cursor)

    def test_future_schema_refuses_destructive_migration(self):
        with sqlite3.connect(self.path) as db:
            db.execute('PRAGMA user_version=99')
        with self.assertRaises(RuntimeError):
            Catalog(self.path)
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 99)

    def test_transaction_failure_keeps_no_partial_job_or_event(self):
        with self.db.transaction() as db:
            db.execute("CREATE TRIGGER fail_event BEFORE INSERT ON events BEGIN SELECT RAISE(FAIL,'disk fixture'); END")
        with self.assertRaises(sqlite3.Error):
            self.db.enqueue('run', run_payload(), 'k')
        self.assertEqual(self.db.jobs(), [])
        self.assertEqual(self.db.events(), [])


@unittest.skipUnless(WEB_AVAILABLE, 'Install backend/requirements.lock in a venv for HTTP contract tests')
class ApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        directory = Path(self.tmp.name)
        self.fake = FakeWorker()
        self.settings = Settings(directory / 'db.sqlite', directory / 'worker.sock', directory / 'runs', TOKEN,
                                 hosts=('testserver', '127.0.0.1', 'localhost'))
        self.app = create_app(self.settings, self.fake)
        # Manual reconciliation gives deterministic contract tests without a background clock.
        self.client = TestClient(self.app, headers={'Authorization': 'Bearer ' + TOKEN})
        self.record = self.client.post('/api/v1/configs', json=config()).json()

    def test_auth_host_origin_and_closed_schemas(self):
        self.assertEqual(self.client.get('/api/v1/runs', headers={'Authorization': ''}).status_code, 401)
        self.assertEqual(self.client.get('/api/v1/health/live', headers={'Authorization': ''}).status_code, 200)
        self.assertEqual(self.client.get('/api/v1/runs', headers={'Origin': 'null'}).status_code, 403)
        self.assertEqual(self.client.get('/api/v1/runs', headers={'Host': 'evil.example'}).status_code, 403)
        response = self.client.post('/api/v1/network/start', json={'profile': 'A', 'actor': 'test', 'argv': ['sh']})
        self.assertEqual(response.status_code, 422)
        self.assertIn('request_id', response.json()['error'])
        self.assertEqual(self.client.post('/api/v1/network/decisions', json=dict(expected_session_id=SESSION,
                         expected_network_config_hash=config_hash('A'), actor='test', profile='B',
                         decision='apply', confirmed=False), headers={'Idempotency-Key': 'unconfirmed'}).status_code, 422)
        self.assertEqual(self.client.get('/api/v1/exec').status_code, 404)

    def test_browser_can_read_rejections_from_allowed_origin(self):
        origin = self.settings.origins[0]
        denied = self.client.get('/api/v1/runs', headers={'Authorization': '', 'Origin': origin})
        self.assertEqual(denied.status_code, 401)
        self.assertEqual(denied.headers['Access-Control-Allow-Origin'], origin)
        self.assertEqual(denied.headers['Access-Control-Expose-Headers'], 'X-Request-ID')
        self.assertEqual(denied.json()['error']['request_id'], denied.headers['X-Request-ID'])
        forbidden = self.client.get('/api/v1/runs', headers={'Origin': 'http://evil.example'})
        self.assertEqual(forbidden.status_code, 403)
        self.assertNotIn('Access-Control-Allow-Origin', forbidden.headers)

    def test_hostile_input_is_rejected_without_server_error(self):
        # The default TestClient re-raises server exceptions, so any 500 fails this test loudly.
        for headers, expected in (({'Authorization': 'Bearer \u00e9'.encode('latin-1')}, 401),
                                  ({'Host': '[::1'}, 403)):
            with self.subTest(headers=headers):
                self.assertEqual(self.client.get('/api/v1/runs', headers=headers).status_code, expected)
        good = config()
        rate = dict(good, workload=dict(good['workload'], rate_rps_per_flow=10**400))
        timeout = dict(good, execution=dict(good['execution'], timeout_ms=10**400))
        for bad in (dict(good, description=float('nan')), dict(good, description='\ud800'),
                    dict(good, config_id='\ud800'), rate, timeout):
            for path in ('/api/v1/configs', '/api/v1/configs/validate'):
                response = self.client.post(path, content=json.dumps(bad), headers={'Content-Type': 'application/json'})
                self.assertEqual(response.status_code, 422, response.text)
                self.assertEqual(response.json()['error']['code'], 'invalid_config')
        response = self.client.post('/api/v1/runs', headers={'Idempotency-Key': 'surrogate', 'Content-Type': 'application/json'},
                                    content=json.dumps(dict(config_record_id='\ud800', profile='A', expected_session_id=SESSION,
                                                            expected_network_config_hash=config_hash('A'))))
        self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual(self.client.get('/api/v1/runs').status_code, 200)

    def start(self, key='start'):
        return self.client.post('/api/v1/runs', json=dict(config_record_id=self.record['config_record_id'],
                   profile='A', expected_session_id=SESSION, expected_network_config_hash=config_hash('A')),
                   headers={'Idempotency-Key': key})

    def test_outbox_retry_and_api_restart_keep_one_snapshot(self):
        first = self.start()
        self.assertEqual(first.status_code, 202, first.text)
        ident = first.json()['run_id']
        self.assertEqual(self.start().json()['run_id'], ident)
        self.assertEqual(self.start().status_code, 200)
        self.app.state.coordinator.reconcile()
        self.app.state.coordinator.reconcile()
        self.assertEqual(len(self.fake.jobs), 1)
        # A new config version cannot mutate a queued snapshot.
        changed = config()
        changed['execution']['seed'] = 10
        self.client.post('/api/v1/configs', json=changed)
        app2 = create_app(self.settings, self.fake)
        app2.state.coordinator.reconcile()
        self.assertEqual(app2.state.catalog.job(ident)['payload']['config']['execution']['seed'], 0)
        self.assertEqual(len(self.fake.jobs), 1)

    def test_retry_replays_when_worker_is_unavailable(self):
        original = self.start()
        self.fake.available = False
        replay = self.start()
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(replay.json()['run_id'], original.json()['run_id'])

    def test_worker_down_is_503_and_no_new_job(self):
        self.fake.available = False
        self.assertEqual(self.start().status_code, 503)
        self.assertEqual(self.app.state.catalog.jobs(), [])

    def test_dependency_states_and_no_fabricated_empty_alerts(self):
        job = self.start().json()
        ident = job['run_id']
        for kind in ('alerts', 'recommendations'):
            response = self.client.get(f'/api/v1/runs/{ident}/{kind}')
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()['data_status'], 'dependency_unavailable')
            self.assertIsNone(response.json()['data'])
        self.assertEqual(self.client.get(f'/api/v1/runs/{ident}/metrics').json()['data_status'], 'pending')
        self.assertEqual(self.client.post('/api/v1/compare', json={'run_a_id': ident, 'run_b_id': ident}).status_code, 503)
        self.assertEqual(self.client.get('/api/v1/runs/missing/alerts').status_code, 404)

    def test_database_lock_returns_explicit_503(self):
        connection = sqlite3.connect(self.settings.database, isolation_level=None)
        self.addCleanup(connection.close)
        connection.execute('BEGIN IMMEDIATE')
        response = self.client.get('/api/v1/runs')
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()['error']['code'], 'storage_unavailable')
        connection.rollback()
        self.assertEqual(self.client.get('/api/v1/runs').status_code, 200)

    def test_cancel_and_openapi(self):
        ident = self.start().json()['run_id']
        self.assertEqual(self.client.post(f'/api/v1/runs/{ident}/cancel').status_code, 202)
        self.assertTrue(self.app.state.catalog.job(ident)['cancel_requested'])
        schema = self.client.get('/openapi.json').json()
        self.assertIn('/api/v1/runs', schema['paths'])
        self.assertIn('/api/v1/network/decisions', schema['paths'])
        self.assertEqual(self.client.get('/api/v1/events?cursor=-1').status_code, 422)
        self.assertEqual(self.client.get('/api/v1/events', headers={'Last-Event-ID': 'bad'}).status_code, 422)


class BoundaryTests(unittest.TestCase):
    def test_unknown_profile_can_only_be_stopped_with_null_hash(self):
        payload = dict(expected_session_id=SESSION, expected_network_config_hash=None, actor='operator')
        self.assertEqual(validate_job('stop', payload), payload)
        with self.assertRaises(ServiceError):
            validate_job('verify', payload)
        with self.assertRaises(ServiceError):
            validate_job('decision', dict(payload, profile='A', decision='apply', confirmed=True))
        fake = type('Network', (), {'session_id': SESSION, 'profile': None})()
        check_expected_state(fake, payload)

    def test_revalidates_rpc_and_config(self):
        for payload in (dict(run_payload(), argv=['sh']), dict(run_payload(), expected_session_id='../../tmp')):
            with self.assertRaises(ServiceError):
                validate_job('run', payload)
        bad = config()
        bad['execution']['cmd'] = 'evil'
        with self.assertRaises(ServiceError):
            workload_config(bad)
        fake = type('Network', (), {'session_id': SESSION, 'profile': 'A'})()
        check_expected_state(fake, {'expected_session_id': SESSION, 'expected_network_config_hash': config_hash('A')})
        for data in ({'expected_session_id': 'wrong'}, {'expected_network_config_hash': config_hash('B')}):
            with self.assertRaises(RuntimeError):
                check_expected_state(fake, data)

    def test_manifest_detects_missing_modified_symlink_and_traversal(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / 'raw.txt'
            path.write_bytes(b'raw')
            artifact = {'relative_path': 'raw.txt', 'size_bytes': 3, 'sha256': hashlib.sha256(b'raw').hexdigest()}
            self.assertEqual(artifact_file(root, artifact)[1], b'raw')
            path.write_bytes(b'new')
            with self.assertRaises(ServiceError):
                artifact_file(root, artifact)
            for value in ('../raw.txt', str(path)):
                with self.assertRaises(ServiceError):
                    confined_file(root, value)
            path.unlink()
            path.symlink_to('/etc/passwd')
            with self.assertRaises(ServiceError):
                artifact_file(root, artifact)
            path.unlink()
            with self.assertRaises(ServiceError):
                artifact_file(root, artifact)

    def test_worker_replay_and_cancel_intent_are_durable(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            worker = Worker(ROOT, root / 'state', root / 'runs')
            self.addCleanup(worker.lock_file.close)
            p = run_payload()
            fingerprint = digest({'kind': 'run', 'payload': p})
            with mock.patch.object(worker, 'execute') as execute:
                first = worker.submit('a' * 32, 'run', p, fingerprint)
                worker.submit('a' * 32, 'run', p, fingerprint)
                self.assertEqual(execute.call_count, 1)
            worker.cancel(first['job_id'])
            seq = worker.data['seq']
            worker.cancel(first['job_id'])
            self.assertEqual(seq, worker.data['seq'])
            journal = json.loads(worker.journal.read_text())
            self.assertTrue(journal['jobs'][first['job_id']]['cancel_requested'])
            with self.assertRaises(ServiceError):
                worker.dispatch({'action': 'exec', 'argv': ['sh']})
            with self.assertRaises(ServiceError):
                worker.submit('a' * 32, 'run', p, 'wrong-digest')
            with self.assertRaises(ServiceError):
                worker.submit('b' * 32, 'run', p, fingerprint)

    def test_lost_operator_result_requires_reconciliation_not_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            worker = Worker(ROOT, root / 'state', root / 'runs')
            self.addCleanup(worker.lock_file.close)
            payload = dict(expected_session_id=SESSION, expected_network_config_hash=config_hash('A'),
                           actor='fixture', profile='B', decision='apply', confirmed=True)
            fingerprint = digest({'kind': 'decision', 'payload': payload})
            with mock.patch.object(worker, 'execute'):
                job = worker.submit('e' * 32, 'decision', payload, fingerprint)
            job = worker.data['jobs'][job['job_id']]
            with mock.patch.object(worker, 'execute_operation', side_effect=TimeoutError('lost response fixture')):
                worker.execute(job)
            self.assertEqual(job['state'], 'recovery_required')
            with mock.patch.object(worker, 'execute') as execute:
                worker.submit(job['job_id'], 'decision', payload, fingerprint)
                execute.assert_not_called()
            with mock.patch.object(worker, 'status', return_value={'available': False}), \
                 mock.patch.object(__import__('control.networkctl', fromlist=['SOCKET']), 'SOCKET') as socket:
                socket.exists.return_value = True
                with self.assertRaises(ServiceError) as error:
                    worker.resolve(job['job_id'], True, 'operator')
                self.assertEqual(error.exception.status, 503)
            self.assertEqual(job['state'], 'recovery_required')
            with mock.patch.object(worker, 'status', return_value={'available': True, 'active_commands': 0}):
                resolved = worker.resolve(job['job_id'], True, 'operator')
            self.assertEqual(resolved['state'], 'failed')
            self.assertTrue(resolved['recovery_acknowledgement']['confirmed'])

    def test_journal_write_failure_never_launches_a_job(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            worker = Worker(ROOT, root / 'state', root / 'runs')
            self.addCleanup(worker.lock_file.close)
            original = worker.journal.read_bytes()
            payload = run_payload()
            with mock.patch('backend.web.worker.atomic_json', side_effect=OSError('disk full fixture')), \
                 mock.patch.object(worker, 'execute') as execute:
                with self.assertRaises(ServiceError):
                    worker.submit('c' * 32, 'run', payload, digest({'kind': 'run', 'payload': payload}))
                execute.assert_not_called()
            self.assertEqual(worker.journal.read_bytes(), original)
            with self.assertRaises(ServiceError) as error:
                worker.dispatch({'action': 'ping'})
            self.assertEqual(error.exception.code, 'worker_storage_unavailable')

    def test_degraded_testbed_blocks_runs_and_apply_but_allows_stop(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            worker = Worker(ROOT, root / 'state', root / 'runs')
            self.addCleanup(worker.lock_file.close)
            status = {'success': True, 'available': True, 'session_id': SESSION, 'config_hash': config_hash('A'), 'profile': 'A',
                      'active_commands': 0, 'datapath_ok': False, 'datapath_problems': ['leaf1-eth2: limit is missing']}
            payload = run_payload()
            decision = dict(expected_session_id=SESSION, expected_network_config_hash=config_hash('A'), actor='t',
                            profile='B', decision='apply', confirmed=True)
            with mock.patch.object(worker, 'status', return_value=status):
                for job, call in (({'job_id': 'a' * 32, 'kind': 'run', 'payload': payload}, worker.execute_run),
                                  ({'job_id': 'b' * 32, 'kind': 'decision', 'payload': decision}, worker.execute_operation)):
                    with self.assertRaises(ServiceError) as error:
                        call(job)
                    self.assertEqual(error.exception.code, 'testbed_degraded')
                self.assertEqual(worker.guard(payload), status)
            with mock.patch.object(worker, 'status', return_value=dict(status, datapath_ok=True)):
                self.assertTrue(worker.guard(payload, healthy=True)['datapath_ok'])

    def test_overloaded_run_is_published_and_failure_reason_is_kept(self):
        complete = {'status': 'FAILED', 'windows': {'measurement_window_complete': True}}
        for result, outcome, expected in ((complete, True, None), (complete, False, 'Thiếu số đo'),
                                          (complete, ValueError('HTB differs'), 'HTB differs'),
                                          ({'status': 'FAILED', 'error': 'crash'}, None, 'trước khi đo xong'),
                                          (None, None, 'trước khi đo xong')):
            with self.subTest(outcome=outcome), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                worker = Worker(ROOT, root / 'state', root / 'runs', provider=root / 'provider')
                self.addCleanup(worker.lock_file.close)
                payload = run_payload()
                with mock.patch.object(worker, 'execute'):
                    worker.submit('f' * 32, 'run', payload, digest({'kind': 'run', 'payload': payload}))
                job = worker.data['jobs']['f' * 32]
                behaviour = {'side_effect': outcome} if isinstance(outcome, Exception) else {'return_value': outcome}
                with mock.patch.object(worker, 'execute_run', return_value=(result, 1)), \
                     mock.patch.object(worker, 'cleanup', return_value={'verified': True}), \
                     mock.patch('measurement.tv3_provider.publish', **behaviour) as publish:
                    worker.execute(job)
                self.assertEqual(job['state'], 'failed')
                self.assertEqual(publish.called, result is complete)
                if expected is None:
                    self.assertIsNone(job['tv3_error'])
                else:
                    self.assertIn(expected, job['tv3_error'])

    def test_user_writable_release_refused(self):
        with self.assertRaises(RuntimeError):
            assert_release(ROOT)


class ProviderContractTests(unittest.TestCase):
    """Synthetic contract fixtures only. These do not certify measured TV3 output."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.ident = 'd' * 32
        self.job = {'job_id': self.ident, 'state': 'succeeded', 'result': {
            'profile': 'A', 'workload_config_hash': 'a' * 64, 'hash_schema_version': 2, 'network_config_hash': 'b' * 64,
            'network_session_id': SESSION, 'windows': {'expected_window_s': 10, 'measurement_window_complete': True},
            'data_source': 'real', 'load_sustained': True}}
        directory = self.root / self.ident
        directory.mkdir()
        (directory / 'raw.txt').write_text('CONTRACT FIXTURE ONLY')
        self.raw = [{'relative_path': self.ident + '/raw.txt', 'sha256': hashlib.sha256(b'CONTRACT FIXTURE ONLY').hexdigest()}]
        self.payload = dict(schema_version=1, run_id=self.ident, data_source='real',
                    workload_config_hash='a' * 64, profile='A', network_session_id=SESSION,
                    windows=self.job['result']['windows'], units={'utilization': 'percent'}, sample_count=10,
                    validity={'measurement_window_complete': True}, raw_source=self.raw, data=[])

    def write(self, payload):
        (self.root / self.ident / 'alerts.json').write_text(json.dumps(payload))

    def test_only_confirmed_empty_alerts_are_empty_arrays(self):
        self.assertEqual(tv3_data(None, self.job, 'alerts')['data_status'], 'dependency_unavailable')
        self.assertEqual(tv3_data(self.root, self.job, 'alerts')['data_status'], 'pending')
        self.write(self.payload)
        result = tv3_data(self.root, self.job, 'alerts')
        self.assertEqual(result['data_status'], 'ready')
        self.assertEqual(result['data'], [])
        self.assertIn('provider_sha256', result)

    def test_finished_run_without_link_data_is_not_pending_forever(self):
        for state, tv3_error in (('failed', None), ('cancelled', None), ('succeeded', 'HTB differs')):
            result = tv3_data(self.root, dict(self.job, state=state, tv3_error=tv3_error), 'alerts')
            self.assertEqual(result['data_status'], 'unavailable')
            self.assertEqual(result['reason'], tv3_error or 'Lượt chạy không hoàn tất nên không có số đo liên kết.')
        self.assertEqual(tv3_data(self.root, dict(self.job, state='running'), 'alerts')['data_status'], 'pending')

    def test_stale_nonfinite_and_tampered_raw_are_rejected(self):
        for key, value in [('run_id', 'wrong'), ('workload_config_hash', 'bad'), ('sample_count', True),
                            ('data', [float('nan')]), ('raw_source', []), ('units', {})]:
            bad = copy.deepcopy(self.payload)
            bad[key] = value
            self.write(bad)
            with self.subTest(key=key):
                self.assertEqual(tv3_data(self.root, self.job, 'alerts')['data_status'], 'invalid')
        self.write(self.payload)
        (self.root / self.ident / 'raw.txt').write_text('changed')
        self.assertEqual(tv3_data(self.root, self.job, 'alerts')['data_status'], 'invalid')

    def test_legacy_missing_metadata_is_explicit_and_not_comparable(self):
        result = workload_metrics(self.root, dict(self.job, result={'status': 'OK'}))
        self.assertEqual(result['data_status'], 'unavailable')
        self.assertEqual(result['reason'], 'measurement_metadata_missing')
        b = copy.deepcopy(self.job)
        b['job_id'] = 'e' * 32
        b['result']['profile'] = 'B'
        for key in ('workload_config_hash', 'hash_schema_version'):
            a = copy.deepcopy(self.job)
            bad_b = copy.deepcopy(b)
            a['result'].pop(key)
            bad_b['result'].pop(key)
            with self.assertRaises(ServiceError) as error:
                comparison(self.root, a, bad_b)
            self.assertEqual(error.exception.code, 'invalid_pair')

    def test_compare_requires_verified_provider_provenance(self):
        b = copy.deepcopy(self.job)
        b['job_id'] = 'e' * 32
        b['result']['profile'] = 'B'
        path = self.root / (self.ident + '--' + b['job_id'])
        path.mkdir()
        compare = dict(schema_version=1, data_source='real', input_provenance={
            j['job_id']: {k: j['result'][k] for k in ('workload_config_hash', 'network_config_hash', 'network_session_id', 'profile', 'windows')}
            for j in (self.job, b)}, validity={'network_condition_equivalent': True}, raw_source=self.raw,
            data={'fixture_only': True})
        (path / 'compare.json').write_text(json.dumps(compare))
        self.assertEqual(comparison(self.root, self.job, b)['data_status'], 'ready')
        b['result']['windows']['measurement_window_complete'] = False
        with self.assertRaises(ServiceError):
            comparison(self.root, self.job, b)
