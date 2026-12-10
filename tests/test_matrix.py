"""Matrix planning, acceptance rules and report tables. All measurements here are synthetic."""
import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from analysis import summarize_matrix as analysis
from measurement.tv3_provider import LINK_NAMES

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

    def test_stalled_sender_is_refused_for_either_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'requests.csv'
            self.assertIn('missing', run_matrix.stall(run_matrix.worst_send_lag_ms(path), 5.0))
            for lags, accepted_run in (([2, 99.9, 4], True), ([2, 286.2, 4], False), (['', 4], False)):
                path.write_text('send_lag_ms,status\n' + ''.join(f'{lag},OK\n' for lag in lags))
                self.assertEqual(run_matrix.stall(run_matrix.worst_send_lag_ms(path), 5.0) is None, accepted_run)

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


class SummaryTests(unittest.TestCase):
    def build(self, root, repeats=3):
        attempts = []
        for cell in run_matrix.matrix_plan([1, 8], repeats):
            slow = cell['profile'] == 'A' and cell['flows'] == 8
            directory = root / 'runs' / cell['cell']
            (directory / 'raw').mkdir(parents=True)
            latency = [(200 if slow else 100) + cell['repeat'] + i for i in range(20)]
            with (directory / 'raw/requests.csv').open('w', newline='') as stream:
                writer = csv.writer(stream)
                writer.writerow(['is_warmup', 'status', 'app_response_ms', 'send_lag_ms'])
                writer.writerow([1, 'OK', 9999, 0])
                writer.writerows([0, 'OK', value, 2] for value in latency)
            digest = hashlib.sha256((directory / 'raw/requests.csv').read_bytes()).hexdigest()
            links = [{'link_name': link, 'value_status': 'ok', 'capacity_mbps': 25, 'tx_mbps': 0, 'tx_dropped_pkts': 0, 'rx_dropped_pkts': 1,
                      'rx_mbps': 22 if slow and link == 'leaf1-spine1' else 5} for link in sorted(LINK_NAMES)]
            files = {'job': {'artifacts': [{'name': 'requests.csv', 'sha256': digest}], 'result': {'workload_config_hash': f'h{cell["flows"]}'}},
                     'metrics': {'data': {'ok_measurement_rows': 20, 'app_response_p95_ms': sorted(latency)[18], 'goodput': {'resp_s2c_mbps': 5.0}}},
                     'telemetry': {'data': {'link_metrics': links}},
                     'alerts': {'data': [{'link_name': 'leaf1-spine1'}] if slow else []},
                     'recommendations': {'data': [{'suggested_profile': 'B'}] if slow else []}}
            for name, value in files.items():
                (directory / f'{name}.json').write_text(json.dumps(value))
            attempts.append(dict(cell, attempt=1, job_id=cell['cell'], directory=f'runs/{cell["cell"]}', valid=True, reason=None))
        base = json.loads((ROOT / 'workload/configs/matrix-base.json').read_text())
        manifest = {'label': 't', 'started_utc': 'now', 'kernel': 'k', 'identity': {'network_session_id': 's'}, 'base_config': base,
                    'plan': run_matrix.matrix_plan([1, 8], repeats), 'attempts': attempts}
        (root / 'manifest.json').write_text(json.dumps(manifest))
        return manifest

    def summarize(self, root):
        with mock.patch.object(analysis, 'charts', return_value=[]), mock.patch('sys.stdout'), mock.patch('sys.stderr'):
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

    def test_one_repeat_never_shows_a_trend(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.build(root, repeats=1)
            self.assertEqual(self.summarize(root), 0)
            self.assertIn('chưa đủ lần lặp', (root / 'out/report.md').read_text())

    def test_edited_raw_or_mixed_configurations_are_refused(self):
        for damage in ('csv', 'config', 'failed'):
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
                    metrics['data']['app_response_p95_ms'] += 1
                    (target / 'metrics.json').write_text(json.dumps(metrics))
                self.assertEqual(self.summarize(root), 1)
                self.assertFalse((root / 'out').exists())

    def test_missing_cells_are_announced(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = self.build(root)
            manifest['attempts'][0].update(valid=False, reason='target load was not sustained')
            (root / 'manifest.json').write_text(json.dumps(manifest))
            self.assertEqual(self.summarize(root), 2)
            text = (root / 'out/report.md').read_text()
            self.assertIn('CHƯA ĐỦ MA TRẬN', text)
            self.assertIn('target load was not sustained', text)


if __name__ == '__main__':
    unittest.main()
