"""Matrix planning, acceptance rules and report tables. All measurements here are synthetic."""
import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import io
import tempfile
import unittest
from unittest import mock
from urllib.error import HTTPError, URLError

from analysis import summarize_matrix as analysis
from measurement.detect import LINK_NAMES, METHOD
from measurement.tv3_provider import compare_measured

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('run_matrix', ROOT / 'scripts' / 'run-matrix.py')
run_matrix = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run_matrix)


def accepted(profile='A', **changes):
    job = {'state': 'succeeded', 'error': None, 'result': {'load_sustained': True, 'windows': {'measurement_window_complete': True}}}
    data = {kind: {'data_status': 'ready'} for kind in run_matrix.KINDS}
    data['telemetry'].update(validity={'complete_link_coverage': True}, data={'paths': {
        'c1': {'spine': 'spine1'}, 'c2': {'spine': 'spine1' if profile == 'A' else 'spine2'}}})
    job.update(changes)
    return job, data


class PlanTests(unittest.TestCase):
    def test_24_balanced_cells(self):
        plan = run_matrix.matrix_plan([1, 2, 4, 8], 3)
        self.assertEqual(len({c['cell'] for c in plan}), 24)
        for profile in 'AB':
            for flows in (1, 2, 4, 8):
                self.assertEqual(sum(c['profile'] == profile and c['flows'] == flows for c in plan), 3)
        order = [c['profile'] for c in plan[::4]]
        self.assertEqual(order, ['A', 'B', 'B', 'A', 'A', 'B'])  # few switches, and neither profile always first
        self.assertEqual([c['flows'] for c in plan[8:12]], [8, 4, 2, 1])

    def test_only_complete_sustained_runs_on_the_expected_path_count(self):
        for profile in 'AB':
            self.assertIsNone(run_matrix.rejection(*accepted(profile), profile, 4))
        self.assertIn('unexpected paths', run_matrix.rejection(*accepted('A'), 'B', 4))
        self.assertIn('run failed', run_matrix.rejection(*accepted(state='failed', error={'message': 'x'}), 'A', 4))
        job, data = accepted()
        job['result']['load_sustained'] = False
        self.assertIn('not sustained', run_matrix.rejection(job, data, 'A', 4))
        for kind in run_matrix.KINDS:
            job, data = accepted()
            data[kind] = {'data_status': 'unavailable', 'reason': 'HTB differs'}
            self.assertIn(f'{kind} is unavailable', run_matrix.rejection(job, data, 'A', 4))
        job, data = accepted()
        data['telemetry']['validity']['complete_link_coverage'] = False
        self.assertIn('link windows', run_matrix.rejection(job, data, 'A', 4))
        job, data = accepted()
        del data['telemetry']['data']['paths']['c2']
        self.assertIsNone(run_matrix.rejection(job, data, 'A', 1))

    def test_late_sender_is_refused_alike_and_no_cause_is_claimed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'requests.csv'
            self.assertIn('missing', run_matrix.late_send(run_matrix.worst_send_lag_ms(path), 5.0))
            for lags, accepted_run in (([2, 99.9, 4], True), ([2, 286.2, 4], False), (['', 4], False)):
                path.write_text('send_lag_ms,status\n' + ''.join(f'{lag},OK\n' for lag in lags))
                self.assertEqual(run_matrix.late_send(run_matrix.worst_send_lag_ms(path), 5.0) is None, accepted_run)
        # Codex review of PR 21: one slow socket write also makes the next request late, so lag alone proves no VM stall.
        self.assertEqual(run_matrix.late_send(166, 5.0), 'send_lag_ms reached 166, limit 100; cause not determined')
        self.assertIn('independent 20 ms timer was late by up to 3 ms', run_matrix.late_send(166, 5.0, 3.2))

    def test_resume_and_new_directories_cannot_be_confused(self):
        with tempfile.TemporaryDirectory() as directory, mock.patch('sys.stderr'):
            existing = Path(directory)
            for argv in ([directory], [directory, '--resume'], [directory + '/new', '--resume'], [directory + '/new', '--flows', '3']):
                with self.assertRaises(SystemExit):
                    run_matrix.main(['--confirm-apply', '--out', *argv])
            (existing / 'manifest.json').write_text('{}')
            with self.assertRaises(SystemExit):
                run_matrix.main(['--confirm-apply', '--out', directory])

    def test_degraded_or_foreign_testbed_stops_the_matrix(self):
        matrix = run_matrix.Matrix.__new__(run_matrix.Matrix)
        good = {'available': True, 'active_commands': 0, 'datapath_ok': True, 'session_id': 's'}
        with tempfile.TemporaryDirectory() as directory:
            journal = Path(directory) / 'journal.json'
            journal.write_text('{"owned_session_id": "s"}')
            with mock.patch.object(run_matrix, 'JOURNAL', journal):
                for status, jobs, problem in ((dict(good, datapath_ok=False), [], 'lost its rules'), (dict(good, session_id='x'), [], 'belong'),
                                              (dict(good, active_commands=1), [], 'active'), (good, [{'job_id': 'j', 'state': 'recovery_required'}], 'recovery'),
                                              (good, [{'job_id': 'j', 'state': 'failed'}], None)):
                    matrix.http = lambda path, *a: {'/runs': {'runs': jobs}, '/operations': {'operations': []}}.get(path, status)
                    if problem is None:
                        self.assertEqual(matrix.network(), status)
                    else:
                        with self.assertRaisesRegex(run_matrix.MatrixError, problem):
                            matrix.network()


SAMPLES = {1: 150, 8: 1200}
IDENTITY = {'network_session_id': 's', 'boot_id': 'boot', 'release': 'a' * 40}


def synthetic_run(cell, latency, digest='', **telemetry):
    """The job and telemetry documents of one valid run, in the shape the API returns them."""
    slow = cell['profile'] == 'A' and cell['flows'] == 8
    run_id = cell['cell']
    links = [{'link_name': link, 'value_status': 'ok', 'capacity_mbps': 25, 'tx_mbps': 0, 'tx_dropped_pkts': 0, 'rx_dropped_pkts': 1,
              'rx_mbps': 22 if slow and link == 'leaf1-spine1' else 5} for link in sorted(LINK_NAMES)]
    paths = {client: {'spine': run_matrix.PATHS[cell['profile']][client]} for client in (('c1',) if cell['flows'] == 1 else ('c1', 'c2'))}
    job = {'job_id': run_id, 'state': 'succeeded', 'error': None, 'updated_utc': 'now', 'payload': {'config_record_id': f'cfg{cell["flows"]}'},
           'artifacts': [{'name': 'requests.csv', 'sha256': digest}],
           'result': {'profile': cell['profile'], 'workload_config_hash': f'h{cell["flows"]}', 'hash_schema_version': 2, 'load_sustained': True,
                      'network_config_hash': cell['profile'], 'network_session_id': 's', 'windows': {'measurement_window_complete': True, 'expected_window_s': 30},
                      'flows': [{'flow_id': i, 'client_host': f'c{i % 2 + 1}', 'server_host': 'a1', 'actual_rate_rps': 5.0} for i in range(cell['flows'])]}}
    application = {'p95_ms': sorted(latency)[len(latency) * 95 // 100 - 1], 'mean_ms': sum(latency) / len(latency),
                   'goodput_s2c_mbps': 5.0, 'goodput_c2s_mbps': .1, 'samples': len(latency)}
    document = {'data_status': 'ready', 'run_id': run_id, 'method': METHOD, 'network_session_id': 's', 'raw_source': [run_id],
                'validity': {'complete_link_coverage': True, 'shaping_verified': True, 'paths_verified': True},
                'data': {'link_metrics': links, 'boot_id': 'boot', 'shaping_hash': 'x', 'paths': paths, 'link_peak_util_pct': {}, 'application': application}}
    document['data'].update(telemetry)
    return {'job': job, 'telemetry': document}


def synthetic_compare(a, b):
    return dict(compare_measured(a['job'], b['job'], a['telemetry'], b['telemetry']), data_status='ready')


def synthetic_links(directory, job, telemetry):
    """Stands in for analysis.checked_links: the synthetic runs have no kernel counters."""
    if (directory / 'changed-counters').exists():
        raise analysis.DataError('the raw link counters differ')
    saved = {kind: json.loads((directory / f'{kind}.json').read_text())['data'] for kind in ('alerts', 'recommendations')}
    return dict(saved, coverage=True, rows=telemetry['data']['link_metrics'])


def signal(name, value, reference):
    return {'name': name, 'state': 'met', 'value': value, 'reference': reference}


class PairRuleTests(unittest.TestCase):
    def setUp(self):
        self.a, self.b = (synthetic_run({'cell': f'r1-{p}-f8', 'profile': p, 'flows': 8}, [100.0] * 20) for p in 'AB')
        self.result = synthetic_compare(self.a, self.b)

    def problem(self):
        return run_matrix.pair_problem(self.result, self.a, self.b, IDENTITY)

    def test_matching_pair(self):
        self.assertIsNone(self.problem())

    def test_compare_refusals(self):
        for code, message in (('invalid_pair', 'rates do not match'), ('dependency_unavailable', 'not produced')):
            self.result = {'error': {'code': code, 'message': message}}
            self.assertIn(message, self.problem())
        self.result = None
        self.assertIn('not ready', self.problem())

    def test_mismatched_runs(self):
        def change(target, path, value):
            *keys, last = path
            for key in keys:
                target = target[key]
            target[last] = value
        for path, value, expected in (
                (('job', 'result', 'workload_config_hash'), 'other', 'different workloads'),
                (('job', 'result', 'flows', 0, 'actual_rate_rps'), 4.0, 'offered rates'),
                (('job', 'result', 'network_session_id'), 'other', 'another testbed session'),
                (('telemetry', 'data', 'boot_id'), 'other', 'another testbed session or VM boot'),
                (('telemetry', 'data', 'shaping_hash'), 'other', 'HTB'),
                (('telemetry', 'data', 'application', 'samples'), 19, 'samples'),
                (('telemetry', 'data_status'), 'unavailable', 'no link telemetry'),
                (('telemetry', 'run_id'), 'other', 'no link telemetry of its own'),
                (('job', 'state'), 'failed', 'not a succeeded'),
                (('job', 'payload', 'config_record_id'), 'other', 'matched'),
                (('job', 'result', 'load_sustained'), False, 'did not sustain'),
                (('job', 'result', 'windows'), {'measurement_window_complete': False}, 'measurement window'),
                (('telemetry', 'data', 'application', 'p95_ms'), 1.0, 'differs from the saved')):
            with self.subTest(path=path):
                self.setUp()
                change(self.b, path, value)
                self.assertIn(expected, self.problem())

    def test_compare_of_other_runs(self):
        self.result['input_provenance']['r9-A-f8'] = self.result['input_provenance'].pop('r1-A-f8')
        self.assertIn('other runs', self.problem())


class RunnerTests(unittest.TestCase):
    """The whole runner against a fake API. Codex review of PR 21: refused pairs must not count as success."""
    def run_matrix(self, refuse=None, resume=None, out=None, options=()):
        fake = self

        class Fake(run_matrix.Matrix):
            def __init__(self, args):
                self.args, self.out, self.manifest_path = args, args.out, args.out / 'manifest.json'
                self.profile = 'A'

            def preflight(self):
                self.manifest['identity'] = self.manifest['identity'] or dict(IDENTITY)
                self.save()

            def ready(self):
                pass

            @staticmethod
            def here():
                return {key: IDENTITY[key] for key in ('boot_id', 'release')}

            def expected(self):
                return {'profile': self.profile}, {}

            def prepare_profile(self, cell):
                pass

            def call(self, path, payload=None, key=None):
                answer = self.answer(path, payload, key)
                return answer if isinstance(answer, tuple) else (201 if path == '/configs' else 200, answer)

            def answer(self, path, payload, key):
                if path == '/network/status':
                    return {'session_id': fake.session}
                if path == '/configs':
                    return {'config_record_id': f'cfg{payload["workload"]["concurrency"]}'}
                if path == '/runs':
                    if key not in fake.keys:
                        ident = f'job{len(fake.keys)}'
                        fake.keys[key] = ident
                        fake.jobs[ident] = synthetic_run({'cell': ident, 'profile': payload['profile'], 'flows': int(payload['config_record_id'][3:])}, [100.0] * 20)
                    if fake.after_submit:
                        raise fake.after_submit.pop(0)
                    return {'job_id': fake.keys[key]}
                if path == '/compare':
                    a, b = fake.jobs[payload['run_a_id']], fake.jobs[payload['run_b_id']]
                    flows = len(a['job']['result']['flows'])
                    fake.compared += 1
                    return refuse[flows] if refuse and flows in refuse else synthetic_compare(a, b)
                ident, *kind = path.removeprefix('/runs/').split('/')
                if not kind:
                    return fake.jobs[ident]['job']
                return fake.jobs[ident]['telemetry'] if kind == ['telemetry'] else {'data_status': 'ready'}

        out = out or Path(self.directory.name) / 'm'
        argv = ['--confirm-apply', '--out', str(out), '--flows', '1,8', '--repeats', '1', *options]
        with mock.patch.object(run_matrix, 'Matrix', Fake), mock.patch.object(run_matrix, 'RUNS', self.runs), \
                mock.patch.object(run_matrix, 'worst_send_lag_ms', lambda path: self.lags.pop(0) if self.lags else 1.0), \
                mock.patch.object(run_matrix, 'examine', self.examine), \
                mock.patch('sys.stdout'), mock.patch('sys.stderr'):
            code = run_matrix.main(argv)
        return code, json.loads((out / 'manifest.json').read_text())

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.runs = Path(self.directory.name) / 'worker'
        self.keys, self.jobs, self.lags, self.after_submit, self.session, self.compared = {}, {}, [], [], 's', 0
        self.examine = lambda out, manifest: ([], [], [], [], [])  # the fake runs have no raw files

    def test_damaged_run_files_never_leave_a_complete_matrix(self):
        # Found while reviewing the fix above: resume checked the Compare files only, so it still reported a complete
        # matrix when the raw files of a run were lost or changed and the summary refused them.
        def append(path, text):
            path.write_text(path.read_text() + text)

        damages = {'nothing': lambda run: None,
                   'requests lost': lambda run: (run / 'raw/requests.csv').unlink(),
                   'requests changed': lambda run: append(run / 'raw/requests.csv', '0,OK,1\n'),
                   'counters changed': lambda run: (run / 'changed-counters').touch(),
                   'metrics lost': lambda run: (run / 'metrics.json').unlink(),
                   'metrics not json': lambda run: (run / 'metrics.json').write_bytes(b'\xff'),
                   'job is a list': lambda run: (run / 'job.json').write_text('[]'),
                   'telemetry is empty': lambda run: (run / 'telemetry.json').write_text('{}')}
        self.examine = analysis.examine
        for number, (name, damage) in enumerate(damages.items()):
            with self.subTest(damage=name), mock.patch.object(analysis, 'checked_links', synthetic_links):
                out = Path(self.directory.name) / f'e{number}'
                manifest = SummaryTests().build(out)
                for run in manifest['attempts']:
                    self.jobs[run['job_id']] = {kind: json.loads((out / run['directory'] / f'{kind}.json').read_text()) for kind in ('job', 'telemetry')}
                (out / 'manifest.json').write_text(json.dumps(dict(manifest, complete=True)))
                damage(out / 'runs/r1-A-f8')
                code, manifest = self.run_matrix(options=['--resume'], out=out)
                good = name == 'nothing'
                self.assertEqual((code, manifest['complete'], len(manifest['attempts'])), (0 if good else 1, good, 12))
                self.assertEqual(SummaryTests().summarize(out) == 0, good)

    def test_a_resume_which_stops_half_way_is_not_complete(self):
        out = Path(self.directory.name) / 'm'
        self.assertTrue(self.run_matrix()[1]['complete'])
        with mock.patch.object(run_matrix.Matrix, 'reopen_invalid_pairs', side_effect=KeyboardInterrupt):
            code, manifest = self.run_matrix(options=['--resume'], out=out)
        self.assertEqual((code, manifest['complete']), (130, False))

    def test_complete_matrix(self):
        code, manifest = self.run_matrix()
        self.assertEqual((code, manifest['complete'], len(manifest['attempts'])), (0, True, 4))
        self.assertEqual([(p['pair'], p['state']) for p in manifest['pairs']], [('r1-f1', 'ready'), ('r1-f8', 'ready')])
        self.assertTrue(all(p['run_a_id'] and p['run_b_id'] and p['sha256'] for p in manifest['pairs']))
        self.assertEqual(manifest['attempts'][0]['network_session_id'], 's')

    def test_refused_pair_fails_and_resume_measures_both_sides_again(self):
        refuse = {8: (409, {'error': {'code': 'invalid_pair', 'message': 'rates'}})}
        code, manifest = self.run_matrix(refuse)
        self.assertEqual((code, manifest['complete']), (1, False))
        pair = manifest['pairs'][1]
        self.assertEqual((pair['state'], pair['run_a_id'], pair['run_b_id']), ('invalid', 'job1', 'job3'))
        self.assertIn('rates', pair['reason'])
        code, manifest = self.run_matrix(options=['--resume'])
        self.assertEqual((code, manifest['complete'], len(manifest['attempts'])), (0, True, 6))
        self.assertEqual(sorted(a['job_id'] for a in manifest['attempts'] if not a['valid']), ['job1', 'job3'])
        self.assertIn('Compare refused', manifest['attempts'][1]['reason'])
        self.assertEqual(len(manifest['refused_pairs']), 1)

    def test_unavailable_compare_fails_without_measuring_again(self):
        # Codex re-review of PR 21: only 503 dependency_unavailable was seen as temporary; any other 503 measured two good runs again.
        for number, (status, error) in enumerate(((503, 'dependency_unavailable'), (503, 'storage_unavailable'), (500, None), (409, 'artifact_changed'))):
            with self.subTest(status=status, error=error):
                self.keys, self.jobs, out = {}, {}, Path(self.directory.name) / f'u{number}'
                code, manifest = self.run_matrix({8: (status, {'error': {'code': error, 'message': 'later'}} if error else {})}, out=out)
                self.assertEqual((code, manifest['pairs'][1]['state']), (1, 'unavailable'))
                code, manifest = self.run_matrix(options=['--resume'], out=out)
                self.assertEqual((code, len(manifest['attempts'])), (0, 4))

    def test_rejected_runs_are_kept_and_counted(self):
        self.lags = [1.0, 227.0]
        code, manifest = self.run_matrix()
        self.assertEqual((code, manifest['rejected_runs'], len(manifest['attempts'])), (0, {'A-f8': 1}, 5))
        self.assertIsNotNone(manifest['attempts'][1]['heartbeat_worst_ms'])
        self.lags = [500.0]
        code, manifest = self.run_matrix(out=Path(self.directory.name) / 'n', options=['--max-attempts', '1'])
        self.assertEqual((code, manifest['missing'], manifest['pairs'][0]['state']), (1, ['r1-A-f1'], 'missing'))

    def test_interrupted_submission_is_not_measured_twice(self):
        self.after_submit = [KeyboardInterrupt()]
        code, manifest = self.run_matrix()
        self.assertEqual((code, len(self.jobs)), (130, 1))
        self.assertNotIn('job_id', manifest['pending'])
        code, manifest = self.run_matrix(options=['--resume'])
        self.assertEqual((code, len(self.jobs), len(manifest['attempts'])), (0, 4, 4))

    def test_the_key_survives_a_resume_which_gets_no_answer(self):
        # Codex re-review of PR 21: a lost answer erased the key, so the job already running was measured twice.
        self.after_submit = [KeyboardInterrupt(), run_matrix.MatrixError('timed out'), run_matrix.MatrixError('timed out')]
        self.run_matrix()
        for _ in range(2):
            code, manifest = self.run_matrix(options=['--resume'])
            self.assertEqual((code, list(self.keys)), (2, [manifest['pending']['key']]))
        code, manifest = self.run_matrix(options=['--resume'])
        self.assertEqual((code, len(self.jobs), len(manifest['attempts'])), (0, 4, 4))

    def test_resume_on_another_session_changes_nothing(self):
        # Codex re-review of PR 21: the refused resume had already erased the accepted pairs.
        self.run_matrix({8: (409, {'error': {'code': 'invalid_pair', 'message': 'rates'}})})
        path = Path(self.directory.name) / 'm/manifest.json'
        before = path.read_bytes()
        for session in ('other', None):
            self.session = session
            self.assertEqual(self.run_matrix(options=['--resume'])[0], 2)
            self.assertEqual(path.read_bytes(), before)

    def test_accepted_pairs_are_kept_and_not_asked_again(self):
        self.run_matrix({8: (503, {})})
        self.assertEqual(self.compared, 2)
        code, manifest = self.run_matrix({1: (503, {})}, options=['--resume'])  # would now refuse the pair it accepted
        self.assertEqual((code, self.compared), (0, 3))
        self.assertEqual([p['state'] for p in manifest['pairs']], ['ready', 'ready'])

    def test_an_accepted_pair_whose_file_is_lost_or_changed_is_asked_again(self):
        # Codex, third review of PR 21: resume reported a complete matrix which the summary then refused.
        def damaged(pair, out):
            return {'missing': lambda: (out / pair['file']).unlink(), 'changed': lambda: (out / pair['file']).write_text('{}'),
                    'same data, other checksum': lambda: (out / pair['file']).write_text((out / pair['file']).read_text() + ' '),
                    'not json': lambda: (out / pair['file']).write_bytes(b'\xff{')}

        for number, damage in enumerate(('missing', 'changed', 'same data, other checksum', 'not json')):
            with self.subTest(damage=damage):
                self.keys, self.jobs, out = {}, {}, Path(self.directory.name) / f'd{number}'
                _, manifest = self.run_matrix(out=out)
                damaged(manifest['pairs'][0], out)[damage]()
                asked = self.compared
                code, manifest = self.run_matrix({1: (503, {})}, options=['--resume'], out=out)  # cannot be repaired now
                self.assertEqual((code, manifest['complete'], [p['state'] for p in manifest['pairs']]), (1, False, ['unavailable', 'ready']))
                code, manifest = self.run_matrix(options=['--resume'], out=out)
                self.assertEqual((code, manifest['complete'], len(manifest['attempts']), self.compared - asked), (0, True, 4, 2))
                for pair in manifest['pairs']:
                    self.assertEqual(hashlib.sha256((out / pair['file']).read_bytes()).hexdigest(), pair['sha256'])

    def test_a_lost_run_file_is_reported_instead_of_a_complete_matrix(self):
        _, manifest = self.run_matrix()
        out = Path(self.directory.name) / 'm'
        (out / manifest['attempts'][0]['directory'] / 'job.json').unlink()
        code, manifest = self.run_matrix(options=['--resume'])
        self.assertEqual((code, manifest['complete'], manifest['pairs'][0]['state']), (1, False, 'unavailable'))
        self.assertIn('cannot be read', manifest['pairs'][0]['reason'])

    def test_an_unclear_answer_is_an_error_and_a_clear_one_keeps_its_code(self):
        matrix = run_matrix.Matrix.__new__(run_matrix.Matrix)
        matrix.token = 'x'
        for error in (URLError('refused'), TimeoutError('timed out'), ConnectionResetError()):
            with mock.patch.object(run_matrix, 'urlopen', side_effect=error), self.assertRaises(run_matrix.MatrixError):
                matrix.call('/runs')
        for body, expected in ((b'{"error": {"code": "busy"}}', {'error': {'code': 'busy'}}), (b'<html>', {})):
            with mock.patch.object(run_matrix, 'urlopen', side_effect=HTTPError('u', 503, 'x', {}, io.BytesIO(body))):
                self.assertEqual(matrix.call('/runs'), (503, expected))


class SummaryTests(unittest.TestCase):
    def build(self, root, repeats=3):
        attempts, documents = [], {}
        for cell in run_matrix.matrix_plan([1, 8], repeats):
            slow = cell['profile'] == 'A' and cell['flows'] == 8
            directory = root / 'runs' / cell['cell']
            (directory / 'raw').mkdir(parents=True)
            latency = [(200 if slow else 100) + cell['repeat'] + i % 20 for i in range(SAMPLES[cell['flows']])]
            with (directory / 'raw/requests.csv').open('w', newline='') as stream:
                writer = csv.writer(stream)
                writer.writerow(['is_warmup', 'status', 'app_response_ms', 'send_lag_ms', 'resp_bytes_received'])
                writer.writerow([1, 'OK', 9999, 0, 65536])
                writer.writerows([0, 'OK', value, 2, 125000 // cell['flows']] for value in latency)
            run = documents[cell['cell']] = synthetic_run(cell, latency, hashlib.sha256((directory / 'raw/requests.csv').read_bytes()).hexdigest())
            alert = {'link_name': 'leaf1-spine1', 'direction': 'rx', 'assessment': 'suspected_bottleneck', 'windows': 5, 'start_utc': 's', 'end_utc': 'e',
                     'utilization_pct': 88, 'utilization_peak_pct': 90, 'dropped_pkts': 1, 'signals': [signal('transfer_time_p50', 170, 24)]}
            files = dict(run, metrics={'data': {'ok_measurement_rows': len(latency), 'app_response_p95_ms': run['telemetry']['data']['application']['p95_ms'],
                                                'app_response_mean_ms': 1, 'goodput': {'resp_s2c_mbps': 5.0}}},
                         alerts={'data': [alert, dict(alert, link_name='x', assessment='high_utilization_only')] if slow else []},
                         recommendations={'data': [{'suggested_profile': 'B'}] if slow else []})
            for name, value in files.items():
                (directory / f'{name}.json').write_text(json.dumps(value))
            attempts.append(dict(cell, attempt=1, job_id=cell['cell'], directory=f'runs/{cell["cell"]}', state='succeeded', valid=True, reason=None))
        pairs = []
        (root / 'compare').mkdir()
        for repeat in range(1, repeats + 1):
            for flows in (1, 8):
                a, b = (f'r{repeat}-{p}-f{flows}' for p in 'AB')
                body = json.dumps(synthetic_compare(documents[a], documents[b]))
                file = f'compare/r{repeat}-f{flows}.json'
                (root / file).write_text(body)
                pairs.append({'pair': f'r{repeat}-f{flows}', 'repeat': repeat, 'flows': flows, 'run_a_id': a, 'run_b_id': b, 'state': 'ready',
                              'reason': None, 'file': file, 'sha256': hashlib.sha256(body.encode()).hexdigest()})
        base = json.loads((ROOT / 'workload/configs/matrix-base.json').read_text())
        manifest = {'label': 't', 'started_utc': 'now', 'kernel': 'k', 'identity': IDENTITY, 'base_config': base,
                    'plan': run_matrix.matrix_plan([1, 8], repeats), 'attempts': attempts, 'pairs': pairs}
        (root / 'manifest.json').write_text(json.dumps(manifest))
        return manifest

    def summarize(self, root):
        with mock.patch.object(analysis, 'charts', return_value=[]), mock.patch.object(analysis, 'checked_links', synthetic_links), mock.patch('sys.stdout'), mock.patch('sys.stderr'):
            return analysis.main([str(root), '--out', str(root / 'out')])

    def test_tables_come_from_raw_requests(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.build(root)
            self.assertEqual(self.summarize(root), 0)
            rows = list(csv.DictReader((root / 'out/aggregate.csv').open()))
            a8 = next(r for r in rows if (r['flows'], r['profile']) == ('8', 'A'))
            self.assertEqual((a8['runs'], float(a8['response_p95_ms_mean']), float(a8['response_p95_ms_sd'])), ('3', 220.0, 1.0))
            self.assertEqual(float(a8['busiest_util_peak_pct_mean']), 88.0)
            self.assertEqual(a8['runs_with_alert'], '3')
            changes = {(r['flows'], r['metric']): r for r in csv.DictReader((root / 'out/comparison.csv').open())}
            self.assertEqual(changes['8', 'response_p95_ms']['trend'], 'giảm')
            self.assertEqual(changes['8', 'goodput_s2c_mbps']['trend'], 'không đổi')
            self.assertEqual(changes['1', 'response_p95_ms']['trend'], 'không đổi')
            self.assertEqual(changes['8', 'response_p95_ms']['exceeds_noise'], 'True')
            self.assertEqual(len(list(csv.DictReader((root / 'out/pairs.csv').open()))), 6 * 4)
            text = (root / 'out/report.md').read_text()
            self.assertIn('| A-f8 | leaf1-spine1 | máy chủ → client | 3 |', text)
            self.assertNotIn('| A-f8 | x |', text)
            self.assertIn('ĐỢT THỬ', text)  # only two of the four load levels

    def test_one_repeat_never_shows_a_trend(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.build(root, repeats=1)
            self.assertEqual(self.summarize(root), 0)
            self.assertIn('chưa đủ lần lặp', (root / 'out/report.md').read_text())

    def test_edited_raw_or_mixed_configurations_are_refused(self):
        for damage in ('csv', 'config', 'failed', 'goodput'):
            with self.subTest(damage=damage), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                self.build(root)
                target = root / 'runs/r1-A-f8'
                if damage == 'csv':
                    with (target / 'raw/requests.csv').open('a') as stream:
                        stream.write('0,OK,1\n')
                elif damage == 'config':
                    job = json.loads((target / 'job.json').read_text())
                    job['result']['workload_config_hash'] = 'other'
                    (target / 'job.json').write_text(json.dumps(job))
                else:
                    metrics = json.loads((target / 'metrics.json').read_text())
                    if damage == 'goodput':
                        metrics['data']['goodput']['resp_s2c_mbps'] = 12.0
                    else:
                        metrics['data']['app_response_p95_ms'] += 1
                    (target / 'metrics.json').write_text(json.dumps(metrics))
                self.assertEqual(self.summarize(root), 2 if damage == 'config' else 1)  # mixed configurations also break the pair
                self.assertFalse((root / 'out/summary.csv').exists())

    def refused(self, change):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = self.build(root)
            change(root, manifest)
            (root / 'manifest.json').write_text(json.dumps(manifest))
            self.assertEqual(self.summarize(root), 2)
            self.assertEqual(sorted(p.name for p in (root / 'out').iterdir()), ['attempts.csv', 'diagnostic.md'])
            return (root / 'out/diagnostic.md').read_text()

    def test_missing_cell_publishes_diagnostics_only(self):
        text = self.refused(lambda root, m: m['attempts'][0].update(valid=False, reason='target load was not sustained'))
        self.assertIn('CHƯA ĐẠT', text)
        self.assertIn('r1-A-f1: no valid run', text)

    def test_refused_or_missing_or_swapped_compare_publishes_diagnostics_only(self):
        def edit(name, **changes):
            return lambda root, m: next(p for p in m['pairs'] if p['pair'] == name).update(changes)

        def drop(root, m):
            m['pairs'].pop()

        def tamper(root, m):
            (root / m['pairs'][0]['file']).write_text('{}')

        def swap(root, m):
            first, second = m['pairs'][0], m['pairs'][2]
            first.update({k: second[k] for k in ('file', 'sha256')})

        for change, expected in ((edit('r1-f8', state='invalid', reason='rates do not match'), 'pair r1-f8: invalid: rates do not match'),
                                 (edit('r1-f8', state='unavailable', reason='503'), 'unavailable'),
                                 (edit('r1-f8', run_b_id='other'), 'pairs other runs'),
                                 (drop, 'never asked'), (tamper, 'changed after'), (swap, 'describes other runs')):
            with self.subTest(expected=expected):
                self.assertIn(expected, self.refused(change))

    def test_labels_which_disagree_with_the_plan_publish_diagnostics_only(self):
        # Codex re-review of PR 21: the tables paired runs by these labels, not by the pairs which Compare accepted.
        def swap_repeats(root, m):
            cells = {a['cell']: a for a in m['attempts']}
            cells['r1-A-f8']['repeat'], cells['r2-A-f8']['repeat'] = 2, 1

        def drop_from_plan(root, m):
            m['plan'] = [c for c in m['plan'] if not (c['repeat'] == 1 and c['flows'] == 8)]
            next(p for p in m['pairs'] if p['pair'] == 'r1-f8').update(state='invalid', reason='rates')

        def drop_one_side(root, m):
            m['plan'] = [c for c in m['plan'] if c['cell'] != 'r1-B-f8']

        def relabel_plan(root, m):
            next(c for c in m['plan'] if c['cell'] == 'r1-A-f8')['repeat'] = 2

        def repeat_run(root, m):
            m['attempts'].append(dict(m['attempts'][0], valid=False))

        for change, expected in ((swap_repeats, 'r1-A-f8: labelled r2-A-f8'), (drop_from_plan, 'r1-A-f8: measured outside the plan'),
                                 (drop_one_side, 'r1-B-f8 is missing'), (relabel_plan, 'labelled r2-A-f8'), (repeat_run, 'listed more than once'),
                                 (lambda root, m: m['pairs'].append(m['pairs'][0]), 'pair r1-f1: listed more than once')):
            with self.subTest(expected=expected):
                self.assertIn(expected, self.refused(change))

    def test_tables_use_exactly_the_checked_pairs(self):
        runs = [{'run_id': f'{side}{n}', 'flows': 8, 'repeat': 1, 'profile': side.upper(), **dict.fromkeys(analysis.COMPARED, value)}
                for side, n, value in (('a', 1, 100.0), ('a', 2, 300.0), ('b', 1, 50.0), ('b', 2, 60.0))]
        checked = [{'flows': 8, 'repeat': 1, 'run_a_id': 'a1', 'run_b_id': 'b1'}]
        self.assertEqual({(r['run_a_id'], r['run_b_id'], r['delta']) for r in analysis.pair_rows(runs, checked)}, {('a1', 'b1', -50.0)})
        self.assertEqual({(r['pairs'], r['A_mean'], r['B_mean']) for r in analysis.compare(runs, checked)}, {(1, 100.0, 50.0)})

    def test_changed_link_counters_are_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            (run / 'raw/run-x').mkdir(parents=True)
            (run / 'raw/run-x/tv3-capture.json').write_text('{}')
            published = {'raw_source': [{'relative_path': 'r/kernel-counters.json', 'sha256': hashlib.sha256(b'{"x": 1}').hexdigest()}]}
            with self.assertRaisesRegex(analysis.DataError, 'raw link counters differ'):
                analysis.checked_links(run, {'result': {}}, published)

    def test_results_never_mix_with_an_earlier_matrix(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.build(root)
            self.assertEqual(self.summarize(root), 0)
            with self.assertRaises(SystemExit):
                self.summarize(root)


if __name__ == '__main__':
    unittest.main()
