"""N18-007 baseline.py: kế hoạch lệnh, tham số và luồng chạy với runner GIẢ.

Fixture ping/iperf3 ở đây là dữ liệu TỔNG HỢP (minh họa), không phải số đo. Bài chạy thật cần Ubuntu VM.
"""
import csv
import json
from pathlib import Path
import tempfile
import unittest

from measurement import baseline
from tests.test_measurement import iperf_fixture


def ping_text(ip, count, lost=()):
    lines = [f'PING {ip} ({ip}) 56(84) bytes of data.']
    for seq in range(1, count + 1):
        if seq not in lost:
            lines.append(f'[{1700000000 + seq * 0.2:.6f}] 64 bytes from {ip}: icmp_seq={seq} ttl=62 time=4.{seq:02d} ms')
    rx = count - len(lost)
    lines += ['', f'--- {ip} ping statistics ---',
              f'{count} packets transmitted, {rx} received, {round((count - rx) / count * 100)}% packet loss, time 3800ms',
              'rtt min/avg/max/mdev = 4.010/4.105/4.200/0.058 ms']
    return '\n'.join(lines) + '\n'


class FakeRunner:
    def __init__(self, profile='A', active=0, lost=(), iperf_fail=False):
        self.profile, self.active, self.lost, self.iperf_fail = profile, active, lost, iperf_fail
        self.calls = []

    def status(self):
        return {'result': {'success': True, 'profile': self.profile, 'active_commands': self.active,
                           'session_id': 'S', 'config_hash': 'H'}}

    def run(self, host, argv, timeout):
        self.calls.append(('run', host, argv[0]))
        if argv[0] == 'ping':
            return {'success': True, 'returncode': 0, 'stdout': ping_text(argv[-1], int(argv[argv.index('-c') + 1]),
                                                                           self.lost)}
        if self.iperf_fail:
            return {'success': False, 'returncode': 1, 'stdout': json.dumps({'error': 'unable to connect'})}
        return {'success': True, 'returncode': 0, 'stdout': json.dumps(iperf_fixture())}

    def start(self, host, argv, timeout):
        self.calls.append(('start', host, argv[0]))
        return object()

    def finish(self, proc, timeout):
        return {'success': True, 'returncode': 0, 'stdout': '{}'}

    def listening(self, host, port):
        return True

    def sleep(self, seconds):
        pass


def rows(path):
    with Path(path).open(encoding='utf-8', newline='') as fh:
        return list(csv.DictReader(fh))


class PlanTests(unittest.TestCase):
    def test_pairs(self):
        self.assertEqual(baseline.parse_pairs('c1-a1, c2-a2'), [('c1', 'a1'), ('c2', 'a2')])
        for bad in ('a1-c1', 'c1a1', 'c1-a1,c1-a1', 'gw-a1', ''):
            with self.assertRaises(ValueError):
                baseline.parse_pairs(bad)

    def test_all_pings_before_any_iperf3(self):
        plan = baseline.build_plan(baseline.DEFAULT_PAIRS, 20, 0.2, True, 10, 2)
        phases = [s['phase'] for s in plan]
        self.assertEqual(phases, ['baseline_idle_ping'] * 4 + ['capacity_diagnostic_iperf3'] * 4)
        self.assertEqual(plan[0]['argv'], ['ping', '-D', '-n', '-c', '20', '-i', '0.2', '-W', '2', '10.18.3.11'])
        self.assertIn('-J', plan[-1]['argv'])
        self.assertEqual(plan[-1]['argv'][2], '10.18.3.12')

    def test_args_validation(self):
        for bad in (['--count', '5'], ['--interval', '0.05'], ['--pairs', 'c1-gw'], ['--label', 'a b']):
            with self.assertRaises(SystemExit):
                baseline.parse_args(bad)

    def test_dry_run(self):
        self.assertEqual(baseline.main(['--dry-run', '--no-iperf3']), 0)

    def test_path_note(self):
        self.assertEqual(baseline.path_note('B', 'c2'), 'spine2')
        self.assertEqual(baseline.path_note('A', 'c2'), 'spine1')


class RunTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def run_main(self, runner, *extra):
        rc = baseline.main(['--label', 't', '--out-root', str(self.tmp), *extra], runner=runner)
        (out,) = list(self.tmp.iterdir())
        return rc, out

    def test_full_run_success(self):
        runner = FakeRunner(profile='B')
        rc, out = self.run_main(runner)
        self.assertEqual(rc, 0)
        result = json.loads((out / 'result.json').read_text())
        self.assertTrue(result['success'], result)
        summary = rows(out / 'baseline-summary.csv')
        self.assertEqual([(r['src_host'], r['dst_host']) for r in summary], baseline.DEFAULT_PAIRS)
        self.assertEqual({r['value_status'] for r in summary}, {'ok'})
        self.assertEqual(summary[2]['path_note'], 'spine2')
        self.assertEqual(float(summary[0]['iperf3_receiver_goodput_mbps']), 1.992)
        self.assertEqual(summary[0]['icmp_loss_pct'], '0.0')
        # every ping ran before the first iperf3 server was started
        kinds = [c[2] for c in runner.calls]
        self.assertEqual(kinds[:4], ['ping'] * 4)
        self.assertNotIn('ping', kinds[4:])
        # step log has UTC timestamps and raw hashes
        log = [json.loads(line) for line in (out / 'baseline-log.jsonl').read_text().splitlines()]
        self.assertEqual(len(log), 8)
        self.assertTrue(all(r['started_utc'].endswith('Z') and r['finished_utc'].endswith('Z') for r in log))
        self.assertTrue((out / 'c1-a1' / 'ping-c1-a1.txt').exists())
        self.assertTrue((out / 'c1-a1' / 'ping-samples.csv').exists())
        self.assertEqual((out / 'exit-code.txt').read_text(), '0\n')

    def test_ping_only(self):
        rc, out = self.run_main(FakeRunner(), '--no-iperf3', '--pairs', 'c1-a1')
        self.assertEqual(rc, 0)
        (row,) = rows(out / 'baseline-summary.csv')
        self.assertEqual(row['iperf3_receiver_goodput_mbps'], '')  # chưa đo -> ô trống, không phải 0
        self.assertEqual(row['value_status'], 'ok')

    def test_loss_fails(self):
        rc, out = self.run_main(FakeRunner(lost=(3,)), '--no-iperf3', '--pairs', 'c1-a1')
        self.assertEqual(rc, 1)
        self.assertFalse(json.loads((out / 'result.json').read_text())['checks']['c1-a1_ping_no_loss'])

    def test_iperf3_error_marks_missing(self):
        rc, out = self.run_main(FakeRunner(iperf_fail=True), '--pairs', 'c1-a1')
        self.assertEqual(rc, 1)
        (row,) = rows(out / 'baseline-summary.csv')
        self.assertEqual(row['value_status'], 'missing')

    def test_refuses_busy_or_stopped_testbed(self):
        rc, out = self.run_main(FakeRunner(active=1))
        self.assertEqual(rc, 1)
        self.assertIn('workload', json.loads((out / 'result.json').read_text())['error'])
        rc2 = baseline.main(['--label', 't2', '--out-root', str(self.tmp)], runner=FakeRunner(profile=None))
        self.assertEqual(rc2, 1)


if __name__ == '__main__':
    unittest.main()
