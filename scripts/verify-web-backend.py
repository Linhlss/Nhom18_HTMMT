#!/usr/bin/python3
"""Real HTTP/worker/Mininet acceptance inside Ubuntu. Requires an idle backend/testbed.

Never stops an existing session. --fault-injection targets only runs started by this script.
Raw evidence stays in the explicitly chosen directory; no bearer token is logged.
"""
import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.process_guard import matches


class Acceptance:
    def __init__(self, args):
        self.args = args
        self.directory = Path(args.out).resolve()
        self.directory.mkdir(parents=True, exist_ok=False)
        self.token = Path('/etc/nhom18/api.token').read_text().strip()
        self.steps = []
        self.owned_session = None
        self.owned_run = None
        self.pcaps = []
        self.report = {'schema_version': 1, 'started_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                       'source_sha': (Path('/opt/nhom18/current/RELEASE_SHA')).read_text().strip(),
                       'driver_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                       'matrix_kind': 'benchmark' if args.benchmark else 'smoke',
                       'environment': {'platform': sys.platform, 'python': sys.version}, 'steps': self.steps}

    def save(self):
        (self.directory / 'report.json').write_text(json.dumps(self.report, indent=2))

    def check(self, name, value, details=None):
        self.steps.append({'name': name, 'passed': bool(value), 'details': details})
        self.save()
        print(('PASS ' if value else 'FAIL ') + name, flush=True)
        if not value:
            raise AssertionError(name + ': ' + repr(details))

    def http(self, method, path, body=None, key=None, auth=True, headers=None):
        request_headers = {'Authorization': 'Bearer ' + self.token} if auth else {}
        request_headers.update(headers or {})
        if body is not None:
            request_headers['Content-Type'] = 'application/json'
        if key:
            request_headers['Idempotency-Key'] = key
        request = urllib.request.Request('http://127.0.0.1:8080' + path,
                    data=json.dumps(body).encode() if body is not None else b'' if method == 'POST' else None,
                    headers=request_headers, method=method)
        try:
            response = urllib.request.urlopen(request, timeout=10)
        except urllib.error.HTTPError as error:
            response = error
        raw = response.read()
        try:
            data = json.loads(raw)
        except (ValueError, UnicodeDecodeError):
            data = {'byte_count': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
        record = {'method': method, 'path': path, 'body': body, 'status': response.status, 'response': data}
        with (self.directory / 'http.jsonl').open('a') as stream:
            stream.write(json.dumps(record) + '\n')
        return response.status, data, raw

    def command(self, label, argv):
        result = subprocess.run(argv, capture_output=True, text=True, timeout=30)
        (self.directory / (label + '.json')).write_text(json.dumps({'argv': argv, 'returncode': result.returncode,
                                                                  'stdout': result.stdout, 'stderr': result.stderr}, indent=2))
        self.check(label, result.returncode == 0, {'exit_code': result.returncode})
        return result

    def ready(self):
        for _ in range(120):
            try:
                code, body, _ = self.http('GET', '/api/v1/health/ready')
                if code == 200:
                    return body
            except OSError:
                pass
            time.sleep(.25)
        raise RuntimeError('Backend did not become ready')

    def network(self):
        code, data, _ = self.http('GET', '/api/v1/network/status')
        self.check('network-status-http', code == 200)
        return data

    def wait(self, ident, run=False, desired=None):
        endpoint = '/api/v1/runs/' if run else '/api/v1/operations/'
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            code, job, _ = self.http('GET', endpoint + ident)
            if code == 200 and (job['state'] in (desired or ('succeeded', 'failed', 'cancelled', 'recovery_required'))):
                return job
            time.sleep(.15)
        raise RuntimeError('Job wait timed out: ' + ident)

    def operation(self, path, body):
        code, job, _ = self.http('POST', path, body, uuid.uuid4().hex)
        self.check(path + '-accepted', code == 202, job)
        return self.wait(job['job_id'])

    def expected(self, actor='codex-vm-acceptance'):
        net = self.network()
        return dict(expected_session_id=net['session_id'], expected_network_config_hash=net['config_hash'], actor=actor)

    def config(self, concurrency, duration=2, count=3, benchmark=False):
        cfg = json.loads((ROOT / 'workload/configs/example-benchmark-4flow.json').read_text())
        cfg.update(config_id='web_acceptance_' + uuid.uuid4().hex[:12], run_kind='smoke')
        cfg['workload'].update(concurrency=concurrency, rate_rps_per_flow=5, req_size_bytes=1024,
                               resp_size_bytes=4096, service_delay_ms=5)
        cfg['execution'].update(warmup_sec=0, duration_sec=duration, max_requests_per_flow=count, timeout_ms=2000)
        if benchmark:
            cfg['run_kind'] = 'benchmark'
            cfg['execution'].update(warmup_sec=2, duration_sec=10, max_requests_per_flow=None)
        code, record, _ = self.http('POST', '/api/v1/configs', cfg)
        self.check('config-created', code == 201, record if code != 201 else None)
        return record

    def start(self, record, profile, key=None):
        net = self.network()
        payload = dict(config_record_id=record['config_record_id'], profile=profile,
                       expected_session_id=net['session_id'], expected_network_config_hash=net['config_hash'])
        code, job, _ = self.http('POST', '/api/v1/runs', payload, key or uuid.uuid4().hex)
        self.check('run-accepted', code == 202, job if code != 202 else None)
        self.owned_run = job['run_id']
        return job, payload

    def assert_idle(self):
        status = self.network()
        self.check('cleanup-active-commands-zero', status.get('active_commands') == 0, status)

    def stream_event(self, after=0):
        request = urllib.request.Request(f'http://127.0.0.1:8080/api/v1/events?cursor={after}',
                                         headers={'Authorization': 'Bearer ' + self.token})
        with urllib.request.urlopen(request, timeout=5) as response:
            for _ in range(100):
                line = response.readline().decode().strip()
                if line.startswith('data: '):
                    event = json.loads(line[6:])
                    with (self.directory / 'sse.jsonl').open('a') as stream:
                        stream.write(json.dumps(event) + '\n')
                    return event
        raise RuntimeError('No SSE event')

    def run(self):
        self.ready()
        status = self.network()
        self.check('testbed-initially-idle', not status.get('available'), status)
        self.check('unauthorized-read', self.http('GET', '/api/v1/runs', auth=False)[0] == 401)
        self.check('foreign-origin-denied', self.http('GET', '/api/v1/runs', headers={'Origin': 'https://evil.invalid'})[0] == 403)
        self.check('no-http-exec', self.http('POST', '/api/v1/network/start', {'profile': 'A', 'actor': 'test', 'argv': ['sh']}, uuid.uuid4().hex)[0] == 422)
        started = self.operation('/api/v1/network/start', {'profile': 'A', 'actor': 'codex-vm-acceptance'})
        self.check('network-start-real', started['state'] == 'succeeded', started)
        self.owned_session = started['result']['session_id']
        for profile in ('A', 'B'):
            if profile == 'B':
                decision = dict(self.expected(), profile='B', decision='apply', confirmed=False)
                self.check('apply-needs-confirm', self.http('POST', '/api/v1/network/decisions', decision, uuid.uuid4().hex)[0] == 422)
                decision['confirmed'] = True
                applied = self.operation('/api/v1/network/decisions', decision)
                self.check('apply-profile-B-verified', applied['state'] == 'succeeded' and applied['result']['after']['profile'] == 'B', applied)
            for concurrency in (1, 2, 4, 8):
                record = self.config(concurrency, benchmark=self.args.benchmark)
                before = self.path_counters()
                self.start_captures(profile, concurrency)
                key = uuid.uuid4().hex
                job, payload = self.start(record, profile, key)
                replay = self.http('POST', '/api/v1/runs', payload, key)
                self.check('same-key-replay', replay[0] == 200 and replay[1]['run_id'] == job['run_id'])
                finished = self.wait(job['run_id'], run=True)
                self.owned_run = None
                expected_count = concurrency * (60 if self.args.benchmark else 3)
                measured_count = concurrency * (50 if self.args.benchmark else 3)
                self.check(f'real-{profile}-{concurrency}-flows', finished['state'] == 'succeeded' and finished['result']['total_requests'] == expected_count
                           and finished['result']['ok_requests'] == expected_count and finished['cleanup']['verified'], finished)
                observed = self.stop_captures()
                after = self.path_counters()
                delta = {k: after[k] - before[k] for k in before}
                self.check(f'path-counters-{profile}-{concurrency}', observed['spine1'] > 0 and (observed['spine2'] > 0 if profile == 'B' and concurrency >= 2 else observed['spine2'] == 0),
                           {'interfaces': {'spine1': 'spine1-eth1/rx_bytes', 'spine2': 'spine2-eth1/rx_bytes'}, 'before': before, 'after': after, 'delta': delta, 'observed_application_packets': observed,
                            'path_method': 'tcpdump IPv4 TCP port 8000; interface byte counters include background traffic'})
                if self.args.benchmark:
                    self.check('complete-measurement-window', finished['result']['windows']['measurement_window_complete'] is True and finished['result']['load_sustained'] is True, finished['result']['windows'])
                code, metrics, _ = self.http('GET', f'/api/v1/runs/{job["run_id"]}/metrics')
                self.check('metrics-backed-by-real-csv', code == 200 and metrics.get('data_source') == 'real'
                           and metrics.get('data', {}).get('ok_measurement_rows') == measured_count, metrics)
                artifacts = finished['artifacts']
                self.check('manifest-present', any(a['name'] == 'artifact-manifest.json' for a in artifacts))
                csv = next(a for a in artifacts if a['name'] == 'requests.csv')
                code, _, raw = self.http('GET', '/api/v1/artifacts/' + csv['artifact_id'])
                self.check('artifact-download-hash', code == 200 and hashlib.sha256(raw).hexdigest() == csv['sha256'])
                self.check('tv3-missing-explicit', self.http('GET', f'/api/v1/runs/{job["run_id"]}/alerts')[1]['data_status'] == 'dependency_unavailable')
                self.assert_idle()
        ignored = self.operation('/api/v1/network/decisions', dict(self.expected(), profile='A', decision='ignore', confirmed=False))
        self.check('ignore-keeps-B', ignored['state'] == 'succeeded' and ignored['result']['after']['profile'] == 'B' and ignored['result']['outcome']['unchanged'], ignored)
        verified = self.operation('/api/v1/network/verify', self.expected())
        self.check('verify-real-forwarding', verified['state'] == 'succeeded', verified)
        first = self.stream_event()
        second = self.stream_event(first['sequence'])
        self.check('sse-replay-monotonic', second['sequence'] > first['sequence'])
        self.negatives(record)
        if self.args.fault_injection:
            self.faults()
        self.report['status'] = 'passed'

    def start_captures(self, profile, concurrency):
        for name in ('spine1', 'spine2'):
            path = self.directory / f'{profile}-{concurrency}-{name}.pcap'
            log = self.directory / f'{profile}-{concurrency}-{name}-tcpdump.log'
            with log.open('xb') as stream:
                process = subprocess.Popen(['tcpdump', '-n', '-U', '-i', name + '-eth1',
                                           '-w', str(path), 'ip and tcp port 8000'],
                                           stdout=stream, stderr=stream, start_new_session=True)
            self.pcaps.append((name, path, process))
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            if all(p.exists() and p.stat().st_size >= 24 for _, p, _ in self.pcaps):
                return
            if any(process.poll() is not None for _, _, process in self.pcaps):
                raise RuntimeError('tcpdump failed before workload; inspect capture logs')
            time.sleep(.05)
        raise RuntimeError('tcpdump capture did not become ready')

    def stop_captures(self):
        observed = {}
        captures, self.pcaps = self.pcaps, []
        for name, path, process in captures:
            if process.poll() is None:
                process.send_signal(signal.SIGINT)
            process.wait(timeout=5)
            result = subprocess.run(['tcpdump', '-n', '-r', str(path), 'ip and tcp port 8000'], capture_output=True, text=True, timeout=10)
            if result.returncode:
                raise RuntimeError('Cannot read recorded PCAP: ' + result.stderr)
            observed[name] = len(result.stdout.splitlines())
            path.with_suffix('.decoded.txt').write_text(result.stdout)
        return observed

    def negatives(self, record):
        expected = self.expected()
        payload = dict(config_record_id=record['config_record_id'], profile='B',
                       expected_session_id=expected['expected_session_id'], expected_network_config_hash=expected['expected_network_config_hash'])
        key = uuid.uuid4().hex
        code, job, _ = self.http('POST', '/api/v1/runs', dict(payload, expected_session_id='f' * 16), key)
        self.check('stale-session-accepted-for-async-preflight', code == 202)
        self.owned_run = job['run_id']
        finished = self.wait(job['run_id'], run=True)
        self.owned_run = None
        self.check('stale-session-fails-without-side-effects', finished['state'] == 'failed' and finished['error']['code'] == 'network_changed', finished)
        self.check('same-key-different-payload-conflict', self.http('POST', '/api/v1/runs', payload, key)[0] == 409)
        self.check('capacity-is-labelled-configured', self.http('GET', '/api/v1/topology')[1].get('capacity_runtime_verified') is False)
        self.check('compare-provider-missing-503', self.http('POST', '/api/v1/compare', {'run_a_id': job['run_id'], 'run_b_id': job['run_id']})[0] == 503)
        self.command('api-account-unprivileged', ['runuser', '-u', 'nhom18-api', '--', '/usr/bin/python3', '-c',
            "import os; assert os.geteuid()!=0; "
            "from pathlib import Path; p=Path('/run/nhom18/network.sock'); "
            "assert not os.access(p,os.R_OK|os.W_OK)"])
        self.command('rpc-peer-isolated', ['runuser', '-u', 'nobody', '--', '/usr/bin/python3', '-c',
            "import os; from pathlib import Path; p=Path('/run/nhom18-web/worker.sock'); assert not os.access(p,os.R_OK|os.W_OK)"])
        self.command('release-read-only-to-api', ['runuser', '-u', 'nhom18-api', '--', '/usr/bin/python3', '-c',
            "import os; assert not os.access('/opt/nhom18/current/workload/runner.py',os.W_OK)"])

    def path_counters(self):
        return {name: int(Path('/sys/class/net/' + name + '-eth1/statistics/rx_bytes').read_text())
                for name in ('spine1', 'spine2')}

    def faults(self):
        record = self.config(2, duration=20, count=80)
        job, payload = self.start(record, 'B')
        self.wait(job['run_id'], run=True, desired=('running',))
        conflict = dict(payload, profile='A')
        code, conflict_result, _ = self.http('POST', '/api/v1/runs', conflict, uuid.uuid4().hex)
        self.check('concurrent-start-busy', code == 409, conflict_result)
        decision = dict(self.expected(), profile='A', decision='apply', confirmed=True)
        self.check('apply-blocked-while-running', self.http('POST', '/api/v1/network/decisions', decision, uuid.uuid4().hex)[0] == 409)
        self.command('api-restart', ['systemctl', 'restart', 'nhom18-api'])
        self.ready()
        live = self.http('GET', '/api/v1/runs/' + job['run_id'])[1]
        self.check('api-restart-preserves-run', live['state'] == 'running' and live['run_id'] == job['run_id'], live)
        self.http('POST', f'/api/v1/runs/{job["run_id"]}/cancel')
        done = self.wait(job['run_id'], run=True)
        self.owned_run = None
        self.check('cancel-cleans-owned-processes', done['state'] == 'cancelled' and done['cleanup']['verified'], done)
        self.assert_idle()
        for target in ('runner', 'worker'):
            record = self.config(2, duration=20, count=80)
            job, _ = self.start(record, 'B')
            self.wait(job['run_id'], run=True, desired=('running',))
            # Wait for namespace launch before fault injection, so cleanup is exercised.
            deadline = time.monotonic() + 10
            while self.network().get('active_commands', 0) < 2 and time.monotonic() < deadline:
                time.sleep(.1)
            if target == 'runner':
                ownership = Path('/var/lib/nhom18-worker/state') / job['run_id'] / 'ownership'
                records = [json.loads(p.read_text()) for p in ownership.glob('runner-*.json')]
                self.check('runner-owned-before-kill', len(records) == 1 and matches(records[0]))
                os.kill(records[0]['pid'], signal.SIGKILL)
            else:
                self.command('worker-sigkill', ['systemctl', 'kill', '--kill-whom=main', '--signal=KILL', 'nhom18-worker'])
                self.ready()
            done = self.wait(job['run_id'], run=True)
            self.owned_run = None
            self.check(target + '-sigkill-recovery', done['state'] == 'failed' and done['cleanup']['verified'], done)
            self.check(target + '-partial-evidence-retained', bool(done['artifacts']))
            self.assert_idle()

    def finish(self):
        if self.pcaps:
            self.stop_captures()
        if self.owned_run:
            self.http('POST', f'/api/v1/runs/{self.owned_run}/cancel')
            self.wait(self.owned_run, run=True)
        if self.owned_session:
            status = self.network()
            if status.get('session_id') == self.owned_session and not status.get('active_commands'):
                result = self.operation('/api/v1/network/stop', self.expected())
                self.check('stop-only-owned-session', result['state'] == 'succeeded', result)
        self.save()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True)
    parser.add_argument('--fault-injection', action='store_true')
    parser.add_argument('--benchmark', action='store_true', help='2 s warmup + 10 s measurement for each matrix run')
    args = parser.parse_args()
    if os.geteuid() != 0 or sys.platform != 'linux':
        parser.error('Run with sudo inside the Ubuntu VM')
    acceptance = Acceptance(args)
    result = 0
    try:
        acceptance.run()
    except Exception as error:
        acceptance.report.update(status='failed', error=str(error))
        print(str(error), file=sys.stderr, flush=True)
        result = 1
    finally:
        try:
            acceptance.finish()
        except Exception as error:
            acceptance.report['cleanup_error'] = str(error)
            acceptance.save()
            print('Cleanup needs inspection: ' + str(error), file=sys.stderr)
            result = 1
    return result


if __name__ == '__main__':
    raise SystemExit(main())
