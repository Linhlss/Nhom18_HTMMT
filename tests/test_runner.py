"""Regressions for the runner entry point and its documented wire protocol."""
import argparse
import json
from pathlib import Path
import socket
import tempfile
import threading
import time
import unittest
from unittest import mock

from workload import framing, runner
from workload.protocol import response_meta, min_response_bytes


class RunnerTests(unittest.TestCase):
    def run_against_server(self, serve, count=1, cancel_event=None):
        listener = socket.socket()
        listener.bind(('127.0.0.1', 0))
        listener.listen(1)
        listener.settimeout(3)
        port = listener.getsockname()[1]
        errors = []

        def worker():
            try:
                with listener:
                    connection, _ = listener.accept()
                    with connection:
                        connection.settimeout(2)
                        serve(connection)
            except Exception as error:
                errors.append(error)

        thread = threading.Thread(target=worker)
        thread.start()
        args = runner.parse_args(['--mode', 'local', '--count', str(count),
                                  '--rate-rps', '50', '--timeout-ms', '250',
                                  '--resp-size-bytes', '4096'])
        if cancel_event is not None:
            args.cancel_event = cancel_event
        flow = runner.build_flow_plan(1, local_mode=True, local_ports=[port])[0]
        result = runner.run_single_flow_30col(flow, args)
        thread.join(timeout=4)
        self.assertFalse(thread.is_alive())
        self.assertEqual(errors, [])
        return result

    @staticmethod
    def reply(connection, request, size=4096):
        now = time.monotonic_ns()
        response = response_meta(request, 'a1', 'OK', now, now, now)
        connection.sendall(framing.encode(response, size))

    def test_short_response_is_rejected(self):
        def serve(connection):
            request, _ = framing.read_frame(connection)
            self.reply(connection, request, min_response_bytes())
        result = self.run_against_server(serve)
        self.assertEqual(result['status'], 'FAILED')
        self.assertEqual(result['records'][0]['status'], 'SIZE_MISMATCH')

    def test_sends_are_independent_of_responses(self):
        def serve(connection):
            # A closed-loop sender deadlocks here. Responses start only after all sends.
            requests = [framing.read_frame(connection)[0] for _ in range(3)]
            for request in reversed(requests):
                self.reply(connection, request)
        result = self.run_against_server(serve, count=3)
        self.assertEqual(result['status'], 'OK')
        self.assertEqual(result['ok_requests'], 3)
        self.assertEqual({row['seq'] for row in result['records']}, {0, 1, 2})

    def test_cancel_stops_sender_and_closes_its_connection(self):
        cancel = threading.Event()
        def serve(connection):
            framing.read_frame(connection)
            cancel.set()
            self.assertEqual(connection.recv(1), b'')
        result = self.run_against_server(serve, count=100, cancel_event=cancel)
        self.assertEqual(result['status'], 'FAILED')
        self.assertTrue(any(row['status'] == 'NOT_SENT' for row in result['records']))

    def test_existing_raw_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'raw.csv'
            output.write_text('historical raw')
            with mock.patch('sys.stderr'):
                self.assertEqual(runner.main(['--csv-out', str(output)]), 2)
            self.assertEqual(output.read_text(), 'historical raw')

    def test_invalid_options_fail_before_network_operations(self):
        for option in (['--rate-rps', 'nan'], ['--req-size-bytes', '1'],
                       ['--timeout-ms', '-1'], ['--duration-sec', '600'],
                       ['--warmup-sec', '1'], ['--count', '0']):
            with self.subTest(option=option), mock.patch('sys.stderr'), self.assertRaises(SystemExit) as error:
                runner.parse_args(option)
            self.assertEqual(error.exception.code, 2)

    def test_status_requires_session_and_success(self):
        for status in ({'profile': 'A'}, {'success': False, 'profile': 'A', 'session_id': 's'}):
            with self.assertRaises(RuntimeError):
                runner.validate_network_status_before_run(status, 'A')

    def test_worker_payload_must_be_an_object_and_have_a_list(self):
        for payload in ('[]', '{"flow_results": 1}'):
            with self.assertRaises(runner.NetworkctlError):
                runner.extract_worker_payload('WORKER_RESULT_JSON:' + payload)

    def test_failed_flow_cannot_produce_success_summary(self):
        args = runner.parse_args(['--mode', 'local', '--concurrency', '1'])
        failure = {'flow_id': 0, 'requests': 1, 'ok_requests': 1, 'error_requests': 0,
                   'status': 'FAILED', 'load_sustained': False}
        result = runner.save_outputs([failure], [], 1, {}, {'profile': 'A', 'session_id': 's'}, args)
        self.assertEqual(result['status'], 'FAILED')
        self.assertEqual(result['data_source'], 'local_loopback')

    def test_file_barrier_gives_both_workers_the_same_start(self):
        with tempfile.TemporaryDirectory() as directory:
            args = argparse.Namespace(sync_dir=directory)
            starts = [[0], [0]]
            threads = [threading.Thread(target=runner.release_start, args=(args, host, start))
                       for host, start in zip(('c1', 'c2'), starts)]
            for thread in threads:
                thread.start()
            sync = Path(directory)
            deadline = time.monotonic() + 2
            while not all((sync / ('ready-' + host)).exists() for host in ('c1', 'c2')):
                self.assertLess(time.monotonic(), deadline)
                time.sleep(.01)
            expected = time.monotonic_ns() + 50_000_000
            (sync / 'start.tmp').write_text(json.dumps({'t0_mono_ns': expected}))
            (sync / 'start.tmp').replace(sync / 'start.json')
            for thread in threads:
                thread.join(timeout=2)
                self.assertFalse(thread.is_alive())
            self.assertEqual(starts, [[expected], [expected]])

    def test_cli_failure_saves_evidence_and_returns_nonzero(self):
        with tempfile.TemporaryDirectory() as directory:
            csv = Path(directory) / 'raw.csv'
            with mock.patch.object(runner, 'orchestrate_mininet', side_effect=RuntimeError('test failure')):
                with mock.patch('sys.stderr'):
                    code = runner.main(['--concurrency', '1', '--csv-out', str(csv),
                                        '--lock-file', str(Path(directory) / 'lock')])
            self.assertEqual(code, 1)
            failure = list(Path(directory).glob('run-*/failure.json'))
            self.assertEqual(len(failure), 1)
            self.assertEqual(json.loads(failure[0].read_text())['status'], 'FAILED')
            self.assertEqual(json.loads((failure[0].parent / 'config.json').read_text())['concurrency'], 1)


if __name__ == '__main__':
    unittest.main()
