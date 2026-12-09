"""N18-007 baseline.py: kế hoạch lệnh, tham số và luồng chạy với runner GIẢ.

Fixture ping/iperf3 ở đây là dữ liệu TỔNG HỢP (minh họa), không phải số đo. Bài chạy thật cần Ubuntu VM.
"""
import contextlib
import csv
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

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
    """Testbed giả: status, exec ping/iperf3 và vòng đời iperf3 server (listening từ start tới finish)."""

    def __init__(self, profile='A', active=0, lost=(), iperf_fail=False):
        self.profile, self.active, self.lost, self.iperf_fail = profile, active, lost, iperf_fail
        self.session, self.config_hash = 'S', 'H-A' if profile == 'A' else 'H-B'
        self.calls = []
        self.server_running = False
        self.finish_called = False

    def status(self):
        return {'result': {'success': self.profile is not None, 'profile': self.profile,
                           'active_commands': self.active, 'session_id': self.session,
                           'config_hash': self.config_hash}}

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
        self.server_running = True
        return object()

    def finish(self, proc, timeout):
        self.finish_called = True
        self.server_running = False
        return {'success': True, 'returncode': 0, 'stdout': '{}'}

    def listening(self, host, port):
        return self.server_running

    def sleep(self, seconds):
        pass


class SwitchProfileMidRun(FakeRunner):
    """R1: operator Apply B sau phép đo đầu tiên (profile/hash đổi, session giữ nguyên)."""

    def __init__(self, field='profile', **kw):
        super().__init__(**kw)
        self.field = field

    def run(self, host, argv, timeout):
        result = super().run(host, argv, timeout)
        if self.field == 'profile':
            self.profile, self.config_hash = 'B', 'H-B'
        elif self.field == 'session':
            self.session = 'S2'
        elif self.field == 'hash':
            self.config_hash = 'H-other'
        elif self.field == 'status_error':
            self.profile = None
        return result


class ApplyRoundTrip(FakeRunner):
    """R1 (A→B→A giữa hai lần đọc status): tuple giống hệt, chỉ audit Apply tăng."""

    def __init__(self):
        super().__init__()
        self.applies = 3

    def apply_events(self):
        return self.applies

    def run(self, host, argv, timeout):
        result = super().run(host, argv, timeout)
        self.applies += 2
        return result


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



class NetworkChangeTests(unittest.TestCase):
    """R1: không được trả success / gắn nhãn cũ khi trạng thái mạng đổi giữa lượt."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def run_main(self, runner, *extra):
        with contextlib.redirect_stdout(io.StringIO()):
            rc = baseline.main(['--label', 't', '--out-root', str(self.tmp), '--no-iperf3', *extra], runner=runner)
        (out,) = list(self.tmp.iterdir())
        return rc, out, json.loads((out / 'result.json').read_text()), rows(out / 'baseline-summary.csv')

    def assert_rejected(self, runner, reason='network_changed'):
        rc, out, result, summary = self.run_main(runner)
        self.assertEqual(rc, 1)
        self.assertFalse(result['success'])
        self.assertEqual((out / 'exit-code.txt').read_text(), '1\n')
        self.assertFalse(result['checks']['network_state_unchanged'])
        self.assertIn(reason, result['error'])
        self.assertNotIn('ok', {r['value_status'] for r in summary})
        # cặp đang đo khi phát hiện đổi: invalid, số đo bị xóa khỏi summary nhưng raw + SHA vẫn giữ
        first = summary[0]
        self.assertEqual((first['value_status'], first['status_reason']), ('invalid', 'network_changed_during_step'))
        self.assertEqual(first['icmp_rtt_p50_ms'], '')
        self.assertTrue(first['ping_raw_sha256'])
        self.assertTrue((out / 'c1-a1' / 'ping-c1-a1.txt').exists())
        self.assertEqual(json.loads((out / 'c1-a1' / 'INVALID.json').read_text())['reason'],
                         'network_changed_during_step')
        # dừng ngay: không chạy các cặp còn lại
        self.assertEqual(len(runner.calls), 1)
        self.assertEqual({r['status_reason'] for r in summary[1:]}, {'run_aborted_network_changed'})
        checks = [json.loads(line) for line in (out / 'state-checks.jsonl').read_text().splitlines()]
        self.assertEqual([c['ok'] for c in checks], [True, False])
        return result

    def test_profile_change_mid_run(self):
        result = self.assert_rejected(SwitchProfileMidRun('profile'))
        self.assertEqual(result['network_state']['profile'], 'A')

    def test_session_change_mid_run(self):
        self.assert_rejected(SwitchProfileMidRun('session'))

    def test_config_hash_change_mid_run(self):
        self.assert_rejected(SwitchProfileMidRun('hash'))

    def test_status_error_mid_run(self):
        self.assert_rejected(SwitchProfileMidRun('status_error'), reason='status_unavailable')

    def test_apply_round_trip_detected_by_audit(self):
        self.assert_rejected(ApplyRoundTrip(), reason='network_changed_apply_audit')

    def test_unchanged_state_checked_around_every_step(self):
        rc, out, result, summary = self.run_main(FakeRunner(profile='B'))
        self.assertEqual(rc, 0)
        self.assertTrue(result['checks']['network_state_unchanged'])
        checks = [json.loads(line) for line in (out / 'state-checks.jsonl').read_text().splitlines()]
        self.assertEqual(len(checks), 4 * 2 + 1)  # trước + sau mỗi ping, và trước summary
        self.assertEqual({r['profile'] for r in summary}, {'B'})


class FailingClient(FakeRunner):
    def __init__(self, failure, **kw):
        super().__init__(**kw)
        self.failure = failure

    def run(self, host, argv, timeout):
        if argv[0] == 'iperf3':
            self.calls.append(('run', host, 'iperf3'))
            if self.failure == 'timeout':
                raise subprocess.TimeoutExpired(argv, timeout, output=b'{"start": {}')
            if self.failure == 'cli_json':
                raise json.JSONDecodeError('Expecting value', '', 0)
        return super().run(host, argv, timeout)


class ServerNeverListens(FakeRunner):
    def listening(self, host, port):
        return False


class ServerExitsEarly(FakeRunner):
    def finish(self, proc, timeout):
        super().finish(proc, timeout)
        return {'success': False, 'returncode': 1, 'stdout': '', 'stderr': 'iperf3: error - unable to start'}


class FinishTimeout(FakeRunner):
    """finish() hết hạn và server vẫn listen: cleanup không xác minh được."""

    def finish(self, proc, timeout):
        self.finish_called = True
        raise subprocess.TimeoutExpired('networkctl exec', timeout)


class IperfFailureTests(unittest.TestCase):
    """R2: sau khi start server, mọi nhánh lỗi vẫn thu/dọn server và ghi log bước lỗi."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def run_main(self, runner, pairs='c1-a1'):
        with contextlib.redirect_stdout(io.StringIO()):
            rc = baseline.main(['--label', 't', '--out-root', str(self.tmp), '--pairs', pairs], runner=runner)
        (out,) = list(self.tmp.iterdir())
        log = [json.loads(line) for line in (out / 'baseline-log.jsonl').read_text().splitlines()]
        return rc, out, json.loads((out / 'result.json').read_text()), log

    def assert_iperf_step_logged(self, log):
        step = log[-1]
        self.assertEqual(step['phase'], 'capacity_diagnostic_iperf3')
        for key in ('host', 'server_host', 'argv', 'server_argv', 'started_utc', 'finished_utc', 'cleanup_verified'):
            self.assertIn(key, step)
        return step

    def test_client_timeout_still_finishes_server(self):
        runner = FailingClient('timeout')
        rc, out, result, log = self.run_main(runner)
        self.assertEqual(rc, 1)
        self.assertTrue(runner.finish_called)
        step = self.assert_iperf_step_logged(log)
        self.assertIn('TimeoutExpired', step['client']['error'])
        self.assertTrue(step['cleanup_verified'])
        self.assertTrue((out / 'c1-a1' / 'iperf3-c1-a1-server.json').exists())
        self.assertEqual((out / 'c1-a1' / 'iperf3-c1-a1-client.json').read_text(), '{"start": {}')  # partial giữ lại
        self.assertFalse(result['checks']['c1-a1_iperf3_client_exit_0'])
        (row,) = rows(out / 'baseline-summary.csv')
        self.assertEqual(row['value_status'], 'missing')
        self.assertEqual(row['iperf3_receiver_goodput_mbps'], '')

    def test_cli_json_error_logged(self):
        runner = FailingClient('cli_json')
        rc, out, result, log = self.run_main(runner)
        self.assertEqual(rc, 1)
        self.assertTrue(runner.finish_called)
        self.assertIn('JSONDecodeError', self.assert_iperf_step_logged(log)['client']['error'])

    def test_server_not_listening_skips_client(self):
        runner = ServerNeverListens()
        rc, out, result, log = self.run_main(runner)
        self.assertEqual(rc, 1)
        self.assertTrue(runner.finish_called)
        step = self.assert_iperf_step_logged(log)
        self.assertFalse(step['server_listening'])
        self.assertEqual(step['client']['error'], 'server_not_listening_client_skipped')
        self.assertNotIn(('run', 'c1', 'iperf3'), runner.calls)

    def test_server_exits_early(self):
        rc, out, result, log = self.run_main(ServerExitsEarly())
        self.assertEqual(rc, 1)
        self.assertFalse(result['checks']['c1-a1_iperf3_server_exit_0'])
        self.assertEqual(self.assert_iperf_step_logged(log)['server']['returncode'], 1)

    def test_finish_timeout_reports_unverified_cleanup_and_stops(self):
        runner = FinishTimeout()
        rc, out, result, log = self.run_main(runner, pairs='c1-a1,c2-a2')
        self.assertEqual(rc, 1)
        step = self.assert_iperf_step_logged(log)
        self.assertIn('TimeoutExpired', step['server']['error'])
        self.assertFalse(step['cleanup_verified'])
        self.assertIn('không xác minh được iperf3 server', result['error'])
        # không chạy iperf3 của cặp thứ hai khi port còn bận
        self.assertEqual([c for c in runner.calls if c[0] == 'start'], [('start', 'a1', 'iperf3')])
        # c1-a1 đã đo xong trước khi cleanup lỗi -> số đo của cặp vẫn hợp lệ; c2-a2 thiếu iperf3; cả lượt FAIL
        self.assertEqual([r['value_status'] for r in rows(out / 'baseline-summary.csv')], ['ok', 'missing'])
        self.assertFalse(result['success'])


    def test_failed_port_probe_cannot_verify_cleanup(self):
        class CleanupProbeFails(FakeRunner):
            def listening(self, host, port):
                if not self.finish_called:
                    return super().listening(host, port)
                with patch.object(baseline, 'networkctl', return_value={
                    'cli_returncode': 1,
                    'result': {'success': False, 'returncode': 1, 'stdout': '', 'stderr': 'ss failed'},
                }):
                    return baseline.NetworkctlRunner().listening(host, port)

        runner = CleanupProbeFails()
        rc, _, result, log = self.run_main(runner, pairs='c1-a1,c2-a2')
        step = self.assert_iperf_step_logged(log)
        self.assertEqual(rc, 1)
        self.assertFalse(step['cleanup_verified'])
        self.assertIn('ss failed', step['cleanup_probe_error'])
        self.assertFalse(result['success'])
        self.assertEqual([c for c in runner.calls if c[0] == 'start'], [('start', 'a1', 'iperf3')])

    def test_occupied_port_is_not_used_or_stopped(self):
        runner = FakeRunner()
        runner.server_running = True
        rc, _, _, log = self.run_main(runner)
        step = self.assert_iperf_step_logged(log)
        self.assertEqual(rc, 1)
        self.assertIn('listener', step['error'])
        self.assertFalse(step['server_started'])
        self.assertFalse(runner.finish_called)
        self.assertTrue(runner.server_running)


class ApplyAuditTests(unittest.TestCase):
    def test_initial_missing_audit_is_zero_and_later_apply_is_counted(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'apply.jsonl'
            with patch.object(baseline, 'APPLY_AUDIT', path):
                runner = baseline.NetworkctlRunner()
                self.assertEqual(runner.apply_events(), 0)
                path.write_text('{"decision":"ignore"}\n{"decision":"apply"}\n')
                self.assertEqual(runner.apply_events(), 1)
                path.write_text('{"decision":')
                with self.assertRaises(ValueError):
                    runner.apply_events()


if __name__ == '__main__':
    unittest.main()
