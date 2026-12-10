#!/usr/bin/env python3
"""Run the official A/B matrix inside the Ubuntu VM through the localhost API.

    sudo /usr/bin/python3 /opt/nhom18/current/scripts/run-matrix.py --out /var/tmp/nhom18-matrix --confirm-apply

Default: profiles A/B x 1/2/4/8 flows x 3 repeats = 24 runs, about 30 minutes. Every attempt is kept and
listed in manifest.json, including failures. --resume repeats only the cells which have no valid run yet.
"""
import argparse
import csv
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import uuid

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

API = 'http://127.0.0.1:8080/api/v1'
TOKEN_FILE = Path('/etc/nhom18/api.token')
RUNS = Path('/var/lib/nhom18-worker/runs')
JOURNAL = Path('/var/lib/nhom18-worker/state/journal.json')
KINDS = ('metrics', 'telemetry', 'alerts', 'recommendations')
TERMINAL = ('succeeded', 'failed', 'cancelled', 'recovery_required')
PATHS = {'A': {'c1': 'spine1', 'c2': 'spine1'}, 'B': {'c1': 'spine1', 'c2': 'spine2'}}
MIN_FREE_BYTES = 10**9


class MatrixError(RuntimeError):
    """The matrix must stop; nothing may be measured in this state."""


def matrix_plan(flows, repeats):
    """Ordered cells. Profile order and flow order alternate so slow drift does not favour one profile."""
    cells = []
    for repeat in range(1, repeats + 1):
        for profile in ('AB' if repeat % 2 else 'BA'):
            ordered = sorted(flows, reverse=repeat % 2 == 0)
            cells += [{'cell': f'r{repeat}-{profile}-f{count}', 'repeat': repeat, 'profile': profile, 'flows': count}
                      for count in ordered]
    return cells


def worst_send_lag_ms(path):
    """Largest delay of any request, warm-up included, against its fixed send schedule."""
    try:
        with path.open(newline='') as stream:
            return max(float(row['send_lag_ms']) for row in csv.DictReader(stream))
    except (OSError, KeyError, ValueError):
        return None


def stall(lag, rate):
    """The sender must keep its schedule. This sees a stalled VM, never the measured response times, so it cannot favour A or B."""
    limit = 500 / rate  # half the interval between two requests of a flow, as in docs/workload-spec.md section 5
    if lag is None:
        return 'request log is missing or incomplete'
    return f'VM stalled: a request left {lag:.0f} ms late, limit {limit:.0f} ms' if lag > limit else None


def rejection(job, data, profile, flows):
    """Why a finished run cannot be used as a data point, or None when it is valid."""
    if job['state'] != 'succeeded':
        return f'run {job["state"]}: {(job.get("error") or {}).get("message")}'
    result = job['result']
    if result.get('load_sustained') is not True:
        return 'target load was not sustained'
    if result['windows'].get('measurement_window_complete') is not True:
        return 'measurement window is incomplete'
    for kind in KINDS:
        if data[kind].get('data_status') != 'ready':
            return f'{kind} is {data[kind].get("data_status")}: {data[kind].get("reason")}'
    telemetry = data['telemetry']
    if telemetry['validity'].get('complete_link_coverage') is not True:
        return 'some link windows are missing'
    used = {'c1'} if flows == 1 else {'c1', 'c2'}
    measured = {client: path['spine'] for client, path in telemetry['data']['paths'].items()}
    if measured != {client: PATHS[profile][client] for client in used}:
        return f'unexpected paths {measured}'
    return None


class Matrix:
    def __init__(self, args):
        self.args, self.out = args, args.out
        self.token = TOKEN_FILE.read_text().strip()
        self.manifest_path = self.out / 'manifest.json'

    def http(self, path, payload=None, expected=(200,)):
        headers, raw = {'Authorization': 'Bearer ' + self.token}, None
        if payload is not None:
            raw = json.dumps(payload).encode()
            headers.update({'Content-Type': 'application/json', 'Idempotency-Key': uuid.uuid4().hex})
        try:
            with urlopen(Request(API + path, raw, headers), timeout=20) as response:
                code, body = response.status, json.load(response)
        except HTTPError as error:
            code, body = error.code, json.load(error)
        except URLError as error:
            raise MatrixError(f'API is not reachable: {error.reason}') from error
        if code not in expected:
            raise MatrixError(f'{path} returned HTTP {code}: {(body.get("error") or {}).get("message")}')
        return body

    def wait(self, kind, job, limit):
        deadline = time.monotonic() + limit
        while time.monotonic() < deadline:
            current = self.http(f'/{kind}/{job["job_id"]}')
            if current['state'] in TERMINAL:
                return current
            time.sleep(.5)
        raise MatrixError(f'Timed out waiting for {job["job_id"]}')

    def save(self):
        temp = self.manifest_path.with_suffix('.tmp')
        temp.write_text(json.dumps(self.manifest, ensure_ascii=False, indent=2) + '\n')
        temp.replace(self.manifest_path)

    def network(self):
        """Return an idle, healthy, owned testbed or stop."""
        jobs = self.http('/runs')['runs'] + self.http('/operations')['operations']
        busy = [job['job_id'] for job in jobs if job['state'] not in ('succeeded', 'failed', 'cancelled')]
        if busy:
            raise MatrixError(f'Another job is active or needs recovery: {busy}')
        status = self.http('/network/status')
        if status.get('available'):
            if status.get('active_commands'):
                raise MatrixError('Namespace commands are active')
            if status.get('datapath_ok') is not True:
                raise MatrixError(f'The testbed lost its rules or limits; stop and start it: {status.get("datapath_problems")}')
            if json.loads(JOURNAL.read_text())['owned_session_id'] != status['session_id']:
                raise MatrixError('The testbed does not belong to the installed worker')
        return status

    def operation(self, name, payload):
        job = self.wait('operations', self.http(f'/network/{name}', dict(payload, actor='run-matrix'), (200, 202)), 240)
        if job['state'] != 'succeeded':
            raise MatrixError(f'{name} {job["state"]}: {job.get("error")}')
        return job

    def preflight(self):
        for remaining in range(14, -1, -1):  # the services may have just been restarted
            try:
                self.http('/health/ready')
                break
            except MatrixError:
                if not remaining:
                    raise
                time.sleep(1)
        if shutil.disk_usage(self.out).free < MIN_FREE_BYTES:
            raise MatrixError('Less than 1 GB is free')
        for unit in ('apt-daily-upgrade.service', 'apt-daily.service'):
            state = subprocess.run(['systemctl', 'is-active', unit], capture_output=True, text=True).stdout.strip()
            if state in ('active', 'activating'):
                raise MatrixError(f'{unit} is running; wait until the automatic update finishes')
        status = self.network()
        if not status.get('available'):
            self.operation('start', {'profile': 'A'})
            status = self.network()
        boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        identity = {'network_session_id': status['session_id'], 'boot_id': boot,
                    'release': (ROOT / 'RELEASE_SHA').read_text().strip()}
        if self.manifest.get('identity') is None:
            self.manifest['identity'] = identity
        elif self.manifest['identity'] != identity:
            raise MatrixError('The VM, testbed session or release changed since this matrix started. A/B pairs must share '
                              'one session: start a new matrix in another directory')
        self.save()

    def expected(self):
        status = self.network()
        if status['session_id'] != self.manifest['identity']['network_session_id']:
            raise MatrixError('The testbed was restarted during the matrix')
        return status, {'expected_session_id': status['session_id'], 'expected_network_config_hash': status['config_hash']}

    def prepare_profile(self, cell):
        status, guard = self.expected()
        if status['profile'] != cell['profile']:
            self.operation('decisions', dict(guard, profile=cell['profile'], decision='apply', confirmed=True))
            status, guard = self.expected()
        verified = self.operation('verify', guard)
        block = f'r{cell["repeat"]}-{cell["profile"]}'
        (self.out / 'verify').mkdir(exist_ok=True)
        (self.out / 'verify' / f'{block}-{verified["job_id"]}.json').write_text(json.dumps(verified, indent=2))
        # Idle RTT of this profile, before any load (docs/metrics-spec.md section 7).
        baseline = subprocess.run([sys.executable, str(ROOT / 'measurement/baseline.py'), '--no-iperf3', '--label', f'idle-{block}',
                                   '--out-root', str(self.out / 'baseline')], capture_output=True, text=True, cwd=ROOT)
        if baseline.returncode:
            raise MatrixError(f'Idle ping baseline failed: {(baseline.stderr or baseline.stdout)[-400:]}')

    def record(self, flows):
        key = str(flows)
        if key not in self.manifest['configs']:
            config = json.loads(json.dumps(self.manifest['base_config']))
            config['config_id'] = f'{self.manifest["label"]}-f{flows}'
            config['workload']['concurrency'] = flows
            self.manifest['configs'][key] = self.http('/configs', config, (201,))['config_record_id']
            self.save()
        return self.manifest['configs'][key]

    def measure(self, cell):
        _, guard = self.expected()
        submitted = self.http('/runs', dict(guard, profile=cell['profile'], config_record_id=self.record(cell['flows'])), (200, 202))
        self.manifest['pending'] = {'cell': cell, 'job_id': submitted['job_id']}
        self.save()
        return self.collect()

    def collect(self):
        """Wait for the submitted run and keep its result, also after this program was interrupted."""
        cell = self.manifest['pending']['cell']
        execution = self.manifest['base_config']['execution']
        job = self.wait('runs', self.manifest['pending'], execution['warmup_sec'] + execution['duration_sec'] + 160)
        data = {kind: self.http(f'/runs/{job["job_id"]}/{kind}') for kind in KINDS}
        source = RUNS / job['job_id']
        lag = worst_send_lag_ms(source / 'requests.csv')
        reason = rejection(job, data, cell['profile'], cell['flows']) or stall(lag, self.manifest['base_config']['workload']['rate_rps_per_flow'])
        attempt = 1 + sum(a['cell'] == cell['cell'] for a in self.manifest['attempts'])
        name = cell['cell'] + (f'-attempt{attempt}' if attempt > 1 else '')
        directory = self.out / 'runs' / name
        shutil.rmtree(directory, ignore_errors=True)  # an interrupted copy of this same attempt
        directory.mkdir(parents=True)
        for kind, value in dict(data, job=job).items():
            (directory / f'{kind}.json').write_text(json.dumps(value, ensure_ascii=False, indent=1) + '\n')
        if source.is_dir():
            shutil.copytree(source, directory / 'raw', ignore=shutil.ignore_patterns('sync'))
        self.manifest['attempts'].append(dict(cell, attempt=attempt, job_id=job['job_id'], directory=f'runs/{name}',
                                              state=job['state'], valid=reason is None, reason=reason, worst_send_lag_ms=lag,
                                              finished_utc=job['updated_utc']))
        self.manifest['pending'] = None
        self.save()
        return reason

    def compare(self):
        done = {a['cell']: a['job_id'] for a in self.manifest['attempts'] if a['valid']}
        (self.out / 'compare').mkdir(exist_ok=True)
        for name, run_a in sorted(done.items()):
            run_b = done.get(name.replace('-A-', '-B-'))
            if '-A-' in name and run_b:
                result = self.http('/compare', {'run_a_id': run_a, 'run_b_id': run_b}, (200, 409, 503))
                if result.get('data_status') != 'ready':
                    print(f'  Compare {name}: {(result.get("error") or {}).get("message")}', flush=True)
                (self.out / 'compare' / f'{name.replace("-A-", "-")}.json').write_text(json.dumps(result, ensure_ascii=False, indent=1) + '\n')

    def run(self):
        if self.args.resume:
            self.manifest = json.loads(self.manifest_path.read_text())
            if self.manifest.get('pending'):
                print('Nhận kết quả của lượt đang dở', flush=True)
                self.collect()
        else:
            self.out.mkdir(mode=0o755, parents=True)
            config = json.loads(self.args.config.read_text())
            self.manifest = {'schema_version': 1, 'label': self.args.label, 'started_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                             'kernel': os.uname().release, 'base_config': config, 'identity': None, 'configs': {},
                             'plan': matrix_plan(self.args.flows, self.args.repeats), 'attempts': []}
            self.save()
        self.preflight()
        plan, current = self.manifest['plan'], None
        missing = []
        for index, cell in enumerate(plan, 1):
            if any(a['cell'] == cell['cell'] and a['valid'] for a in self.manifest['attempts']):
                continue
            block = (cell['repeat'], cell['profile'])
            if block != current:
                print(f'== Lần lặp {cell["repeat"]}, Profile {cell["profile"]}: chuyển, Verify và đo ping lúc rảnh', flush=True)
                self.prepare_profile(cell)
                current = block
            for _ in range(self.args.max_attempts):
                reason = self.measure(cell)
                print(f'[{index}/{len(plan)}] {cell["cell"]}: {"OK" if reason is None else "KHÔNG ĐẠT - " + reason}', flush=True)
                if reason is None:
                    break
            else:
                missing.append(cell['cell'])
        self.compare()
        self.manifest['finished_utc'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        self.manifest['missing'] = missing
        self.save()
        valid = sum(a['valid'] for a in self.manifest['attempts'])
        print(f'Xong: {valid}/{len(plan)} ô có số liệu hợp lệ, {len(self.manifest["attempts"])} lượt đã chạy. Kết quả ở {self.out}')
        return 1 if missing else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--out', type=Path, required=True, help='new directory, or an existing one with --resume')
    parser.add_argument('--confirm-apply', action='store_true', required=True, help='the operator approves switching between A and B')
    parser.add_argument('--config', type=Path, default=ROOT / 'workload/configs/matrix-base.json')
    parser.add_argument('--flows', type=lambda text: [int(x) for x in text.split(',')], default=[1, 2, 4, 8])
    parser.add_argument('--repeats', type=int, default=3)
    parser.add_argument('--max-attempts', type=int, default=3)
    parser.add_argument('--label', default='matrix')
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args(argv)
    if not set(args.flows) <= {1, 2, 4, 8} or len(set(args.flows)) != len(args.flows) or args.repeats < 1 or args.max_attempts < 1:
        parser.error('flows must be distinct values of 1,2,4,8; repeats and max-attempts must be positive')
    if args.resume != args.out.joinpath('manifest.json').exists():
        parser.error('--resume needs an existing matrix directory; without it --out must be new')
    if not args.resume and args.out.exists():
        parser.error('--out already exists')
    try:
        return Matrix(args).run()
    except MatrixError as error:
        print(f'DỪNG: {error}', file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print('Đã dừng. Chạy lại cùng lệnh và thêm --resume để làm tiếp.', file=sys.stderr)
        return 130


if __name__ == '__main__':
    sys.exit(main())
