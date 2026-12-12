#!/usr/bin/python3
"""Independent privileged executor. Journal is execution truth, not the API database."""
import argparse
import copy
import fcntl
import grp
import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import socketserver
import stat
import subprocess
import sys
import threading
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from backend.process_guard import matches
from backend.web.common import (ACTIVE, ID, TERMINAL, ServiceError, atomic_json, digest,
                                dumps, utc, validate_job)
from control import networkctl


class Worker:
    def __init__(self, root, state, runs, api_gid=None, provider=None):
        self.root, self.state, self.runs = Path(root).resolve(), Path(state), Path(runs)
        self.api_gid = api_gid
        self.provider = provider
        self.state.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(self.state, 0o700)
        self.runs.mkdir(mode=0o750, parents=True, exist_ok=True)
        self.storage_error = None
        self.lock = threading.RLock()
        self.stopping = threading.Event()
        self.lock_file = (self.state / 'worker.lock').open('a')
        fcntl.flock(self.lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        self.journal = self.state / 'journal.json'
        self.data = json.loads(self.journal.read_text()) if self.journal.exists() else {
            'schema_version': 1, 'worker_id': uuid.uuid4().hex, 'seq': 0, 'jobs': {}, 'events': [], 'owned_session_id': None}
        if self.data.get('schema_version') != 1:
            raise RuntimeError('Unsupported worker journal schema')
        self.save()
        self.recover()

    def save(self):
        try:
            atomic_json(self.journal, self.data)
        except OSError as error:
            self.storage_error = str(error)
            raise ServiceError('worker_storage_unavailable', 'Worker journal write failed; fix storage and restart worker', 503) from error

    def event(self, job, state, **extra):
        with self.lock:
            if self.storage_error:
                raise ServiceError('worker_storage_unavailable', 'Worker journal needs recovery', 503)
            before = copy.deepcopy(self.data)
            job.update(state=state, updated_utc=utc(), **extra)
            self.data['seq'] += 1
            self.data['events'].append({'seq': self.data['seq'], 'type': state, 'job': copy.deepcopy(job)})
            try:
                self.save()
            except Exception:
                self.data = before
                raise

    def status(self):
        try:
            result = networkctl.request({'action': 'status'}, timeout=10)
            return dict(result, available=bool(result.get('success')))
        except (OSError, ValueError):
            return {'success': False, 'available': False, 'session_id': None, 'profile': None, 'config_hash': None}

    def guard(self, payload, idle=True, healthy=False):
        status = self.status()
        if not status.get('success'):
            raise ServiceError('network_unavailable', 'Start the testbed first', 503)
        for expected, actual in (('expected_session_id', 'session_id'), ('expected_network_config_hash', 'config_hash')):
            if payload[expected] != status.get(actual):
                raise ServiceError('network_changed', 'Network session/configuration changed', 409, {'actual': status})
        if idle and status.get('active_commands', 0):
            raise ServiceError('busy', 'The testbed has active namespace commands')
        if healthy and status.get('datapath_ok') is False:
            raise ServiceError('testbed_degraded', 'Open vSwitch đã mất luật chuyển tiếp hoặc giới hạn băng thông. '
                               'Hãy dừng rồi khởi động lại testbed.', 409, {'problems': status.get('datapath_problems')})
        return status

    def submit(self, job_id, kind, payload, fingerprint):
        if not isinstance(job_id, str) or not ID.fullmatch(job_id):
            raise ServiceError('invalid_request', 'Invalid job ID', 422)
        payload = validate_job(kind, payload)
        if fingerprint != digest({'kind': kind, 'payload': payload}):
            raise ServiceError('invalid_request', 'Digest mismatch', 422)
        with self.lock:
            old = self.data['jobs'].get(job_id)
            if old:
                if old['digest'] != fingerprint:
                    raise ServiceError('idempotency_conflict', 'Worker job identity already used')
                return copy.deepcopy(old)
            busy = [j for j in self.data['jobs'].values() if j['state'] in ACTIVE]
            if busy:
                raise ServiceError('busy', 'Worker has an active or unreconciled operation', details={'job_id': busy[0]['job_id']})
            job = dict(job_id=job_id, run_id=job_id if kind == 'run' else None,
                       operation_id=job_id if kind != 'run' else None, kind=kind, payload=payload,
                       digest=fingerprint, state='queued', created_utc=utc(), updated_utc=utc(),
                       cancel_requested=False, result=None, error=None, artifacts=[], cleanup=None)
            self.data['jobs'][job_id] = job
            self.event(job, 'queued')
            threading.Thread(target=self.execute, args=(job,), daemon=True).start()
            return copy.deepcopy(job)

    def cancel(self, job_id):
        with self.lock:
            job = self.data['jobs'].get(job_id)
            if not job or job['kind'] != 'run':
                raise ServiceError('not_found', 'Worker run not found', 404)
            if job['state'] not in TERMINAL and not job.get('cancel_requested'):
                job['cancel_requested'] = True
                self.event(job, 'cancelling')
            return copy.deepcopy(job)

    def resolve(self, job_id, confirmed, actor):
        if confirmed is not True or not isinstance(actor, str) or not 1 <= len(actor) <= 64 or not actor.isprintable():
            raise ServiceError('confirmation_required', 'Recovery acknowledgement requires confirmed=true and actor', 422)
        with self.lock:
            job = self.data['jobs'].get(job_id)
            if not job:
                raise ServiceError('not_found', 'Job not found', 404)
            if job['state'] != 'recovery_required':
                raise ServiceError('invalid_state', 'Only recovery_required jobs can be acknowledged')
            cleanup = self.cleanup(job) if job['kind'] == 'run' else None
            if any(matches(r) for r in self.records(job)):
                raise ServiceError('busy', 'Owned processes are still alive; inspect before acknowledging')
            status = self.status()
            if not status.get('available') and networkctl.SOCKET.exists():
                raise ServiceError('network_status_unavailable', 'Network action may still be in progress; inspect before acknowledgement', 503)
            if status.get('active_commands', 0):
                raise ServiceError('busy', 'Namespace commands still active; no resources were stopped')
            self.event(job, 'failed', cleanup=cleanup,
                       recovery_acknowledgement={'actor': actor, 'confirmed': True, 'observed_network': status,
                                                 'timestamp_utc': utc()},
                       error={'code': 'recovery_acknowledged', 'message': 'Interrupted operation acknowledged; no network action replayed'})
            return copy.deepcopy(job)

    def ownership(self, job):
        return self.state / job['job_id'] / 'ownership'

    def records(self, job):
        return [json.loads(p.read_text()) for p in self.ownership(job).glob('*.json')]

    def cancel_markers(self, job):
        for sync in (self.runs / job['job_id']).glob('run-*/sync'):
            (sync / 'cancel').touch(exist_ok=True)

    def signal_owned(self, job, sig):
        for record in self.records(job):
            if matches(record) and record['pid'] == record['pgid']:
                try:
                    os.killpg(record['pgid'], sig)
                except ProcessLookupError:
                    pass

    def cleanup(self, job, graceful=5):
        ownership = self.ownership(job)
        ownership.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (ownership / 'launch.lock').open('a') as launch:
            fcntl.flock(launch, fcntl.LOCK_EX)
            (ownership / 'cancel').touch()
        if not (self.runs / job['job_id']).exists():
            return {'verified': True, 'owned_processes_alive': 0, 'reason': 'no_run_side_effects'}
        # First let unique per-run markers stop namespace clients/servers cooperatively.
        self.cancel_markers(job)
        self.signal_owned(job, signal.SIGINT)
        deadline = time.monotonic() + graceful
        while time.monotonic() < deadline:
            if not any(matches(r) for r in self.records(job)):
                break
            time.sleep(.1)
        self.signal_owned(job, signal.SIGTERM)
        time.sleep(.15)
        self.signal_owned(job, signal.SIGKILL)
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline and any(matches(r) for r in self.records(job)):
            time.sleep(.1)
        alive = [r for r in self.records(job) if matches(r)]
        status = self.status()
        deadline = time.monotonic() + 3
        while status.get('active_commands') and time.monotonic() < deadline:
            time.sleep(.1)
            status = self.status()
        same = status.get('session_id') == job['payload'].get('expected_session_id')
        # An unrelated active command is never killed. It requires inspection instead.
        verified = not alive and same and status.get('active_commands') == 0
        return {'verified': verified, 'owned_processes_alive': len(alive),
                'network_session_matches': same, 'active_commands': status.get('active_commands'),
                'network_status': status}

    def recover(self):
        for job in list(self.data['jobs'].values()):
            if job['state'] not in ACTIVE:
                continue
            if job['kind'] == 'run':
                cleanup = self.cleanup(job)
                self.permissions(job)
                artifacts = self.finalize_artifacts(job)
                self.event(job, 'cancelled' if cleanup['verified'] and job.get('cancel_requested') else
                           'failed' if cleanup['verified'] else 'recovery_required',
                           cleanup=cleanup, artifacts=artifacts,
                           error={'code': 'worker_restarted', 'message': 'Worker restarted during execution; partial evidence retained'})
            else:
                self.event(job, 'recovery_required', result={'network_status': self.status()},
                           error={'code': 'operation_interrupted', 'message': 'Inspect current network before resolving this interrupted operation'})

    def permissions(self, job):
        directory = self.runs / job['job_id']
        if not directory.exists():
            return
        for path in [directory, *directory.rglob('*')]:
            if path.is_symlink():
                continue
            if self.api_gid is not None:
                os.chown(path, 0, self.api_gid)
            os.chmod(path, 0o750 if path.is_dir() else 0o640)

    def artifacts(self, job):
        result = []
        directory = self.runs / job['job_id']
        for path in sorted(directory.rglob('*')):
            if path.is_symlink() or not path.is_file() or 'sync' in path.relative_to(directory).parts:
                continue
            raw = path.read_bytes()
            name = path.relative_to(directory).as_posix()
            result.append({'artifact_id': hashlib.sha256((job['job_id'] + '/' + name).encode()).hexdigest(),
                           'run_id': job['job_id'], 'name': name, 'relative_path': job['job_id'] + '/' + name,
                           'size_bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
                           'media_type': 'text/csv' if path.suffix == '.csv' else 'application/json' if path.suffix == '.json' else 'text/plain',
                           'status': 'complete' if (job.get('result') or {}).get('status') == 'OK' else 'partial',
                           'data_source': 'real'})
        return result

    def finalize_artifacts(self, job):
        directory = self.runs / job['job_id']
        if not directory.exists():
            return []
        manifest = directory / 'artifact-manifest.json'
        if not manifest.exists():
            atomic_json(manifest, {'schema_version': 1, 'run_id': job['job_id'],
                                  'artifacts': self.artifacts(job)}, mode=0o640)
        self.permissions(job)
        return self.artifacts(job)

    def execute_run(self, job):
        payload = job['payload']
        status = self.guard(payload, healthy=True)
        if status['profile'] != payload['profile']:
            raise ServiceError('profile_mismatch', 'Requested profile differs from the testbed')
        directory = self.runs / job['job_id']
        directory.mkdir(mode=0o750)
        config_path = directory / 'workload-config.json'
        atomic_json(config_path, payload['config'], mode=0o640)
        ownership = self.ownership(job)
        ownership.mkdir(mode=0o700, parents=True, exist_ok=True)
        if job.get('cancel_requested'):
            return None, 130
        command = ['/usr/bin/python3', str(self.root / 'backend/process_guard.py'),
                   '--directory', str(ownership), '--label', 'runner', '--', '/usr/bin/python3',
                   str(self.root / 'workload/runner.py'), '--config', str(config_path),
                   '--run-id', job['job_id'], '--profile', payload['profile'], '--manage-servers',
                   '--repo-root', str(self.root), '--csv-out', str(directory / 'requests.csv'),
                   '--summary-out', str(directory / 'summary.json'), '--ownership-dir', str(ownership),
                   '--expected-session-id', payload['expected_session_id'],
                   '--expected-network-config-hash', payload['expected_network_config_hash']]
        if self.provider:
            command.append('--collect-links')
        # The preparing journal entry exists before Popen. Wrapper registers before exec.
        with (directory / 'runner.log').open('xb') as log:
            process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT,
                                       start_new_session=True, cwd=self.root)
            deadline = time.monotonic() + 3
            while not self.records(job) and process.poll() is None and time.monotonic() < deadline:
                time.sleep(.01)
            self.event(job, 'cancelling' if job.get('cancel_requested') else 'running')
            maximum = payload['config']['execution']['warmup_sec'] + payload['config']['execution']['duration_sec'] + 100
            deadline = time.monotonic() + maximum
            cancellation_started = False
            while process.poll() is None:
                if job.get('cancel_requested') or time.monotonic() > deadline:
                    self.cancel_markers(job)
                    if not cancellation_started:
                        self.signal_owned(job, signal.SIGINT)
                        cancellation_started = True
                        cancel_deadline = time.monotonic() + 8
                    elif time.monotonic() > cancel_deadline:
                        self.cleanup(job, graceful=1)
                time.sleep(.1)
            rc = process.wait()
        result = json.loads((directory / 'summary.json').read_text()) if (directory / 'summary.json').exists() else None
        return result, rc

    def execute_operation(self, job):
        p, kind = job['payload'], job['kind']
        if kind == 'start':
            if self.status().get('available'):
                raise ServiceError('network_exists', 'Existing testbed must be inspected; worker will not replace it')
            process = subprocess.run(['/usr/bin/python3', str(self.root / 'control/networkctl.py'),
                                      'start', '--profile', p['profile']], capture_output=True, text=True, timeout=65)
            result = json.loads(process.stdout)
            if process.returncode or not result.get('success'):
                raise ServiceError('network_start_failed', 'Network start failed', details=result)
            self.data['owned_session_id'] = result['session_id']
            self.save()
            return result
        before = self.guard(p, healthy=kind == 'decision' and p['decision'] == 'apply')
        if kind == 'stop':
            if before['session_id'] != self.data.get('owned_session_id'):
                raise ServiceError('not_owner', 'Worker may only stop the session it started')
            result = networkctl.request({'action': 'stop', **{k: p[k] for k in ('expected_session_id', 'expected_network_config_hash')}}, timeout=60)
            self.data['owned_session_id'] = None
            self.save()
        elif kind == 'verify':
            result = networkctl.request({'action': 'verify', **{k: p[k] for k in ('expected_session_id', 'expected_network_config_hash')}}, timeout=90)
        else:
            result = networkctl.request({'action': 'apply', 'profile': p['profile'], 'decision': p['decision'],
                                         'confirmed': p['confirmed'], 'actor': p['actor'],
                                         **{k: p[k] for k in ('expected_session_id', 'expected_network_config_hash')}}, timeout=180)
        return {'before': before, 'outcome': result, 'after': self.status(),
                'success': result.get('success') is True, 'actor': p['actor'],
                'actor_identity': 'declared_label_authenticated_by_service_token'}

    def publish_tv3(self, job, result):
        """Return why link data is missing for this finished run, or None when it was published."""
        if not self.provider:
            return None
        if not isinstance(result, dict) or (result.get('windows') or {}).get('measurement_window_complete') is not True:
            return 'Lượt chạy dừng trước khi đo xong.'
        from measurement.tv3_provider import publish
        directory = self.runs / job['job_id']
        try:
            return None if publish(self.provider, directory, result, self.api_gid) else \
                'Thiếu số đo ở một số liên kết nên chưa thể đánh giá cảnh báo.'
        except (ValueError, OSError, RuntimeError, KeyError, TypeError) as error:
            atomic_json(directory / 'tv3-provider-error.json', {'message': str(error)})
            return str(error)

    def execute(self, job):
        try:
            self.event(job, 'preparing')
            if job['kind'] == 'run':
                result, code = self.execute_run(job)
                self.event(job, 'finalizing', result=result, exit_code=code)
                cleanup = self.cleanup(job, graceful=1)
                state = 'cancelled' if job.get('cancel_requested') else 'succeeded' if code == 0 and result and result.get('status') == 'OK' else 'failed'
                if not cleanup['verified']:
                    state = 'recovery_required'
                tv3_error = self.publish_tv3(job, result) if state in ('succeeded', 'failed') else None
                self.permissions(job)
                artifacts = self.finalize_artifacts(job)
                self.event(job, state, cleanup=cleanup, artifacts=artifacts, tv3_error=tv3_error,
                           error=None if state == 'succeeded' else {'code': 'cancelled' if state == 'cancelled' else 'execution_failed', 'message': 'Inspect runner evidence and cleanup details'})
            else:
                result = self.execute_operation(job)
                self.event(job, 'succeeded' if result.get('success') else 'failed', result=result,
                           error=None if result.get('success') else {'code': 'verification_failed', 'message': 'Inspect operation audit/rollback'})
        except Exception as error:
            cleanup = self.cleanup(job, graceful=1) if job['kind'] == 'run' else None
            self.permissions(job)
            interrupted_operation = job['kind'] != 'run' and not isinstance(error, ServiceError)
            self.event(job, 'recovery_required' if interrupted_operation or cleanup and not cleanup['verified'] else 'failed',
                       cleanup=cleanup, artifacts=self.finalize_artifacts(job) if job['kind'] == 'run' else [],
                       error={'code': getattr(error, 'code', 'execution_failed'), 'message': str(error),
                              'details': getattr(error, 'details', None)})

    def dispatch(self, data):
        if self.storage_error:
            raise ServiceError('worker_storage_unavailable', 'Worker journal write failed; fix storage and restart worker', 503)
        if not isinstance(data, dict):
            raise ServiceError('invalid_request', 'RPC object required', 422)
        shapes = {'ping': {'action'}, 'status': {'action'}, 'submit': {'action', 'job_id', 'kind', 'payload', 'digest'},
                  'cancel': {'action', 'job_id'}, 'resolve': {'action', 'job_id', 'confirmed', 'actor'}, 'events': {'action', 'after'}}
        action = data.get('action')
        if action not in shapes or set(data) != shapes[action]:
            raise ServiceError('invalid_request', 'Unknown RPC action/fields', 422)
        if action == 'ping':
            return {'schema_version': 1, 'worker_id': self.data['worker_id']}
        if action == 'status':
            return self.status()
        if action == 'submit':
            return self.submit(data['job_id'], data['kind'], data['payload'], data['digest'])
        if action == 'cancel':
            return self.cancel(data['job_id'])
        if action == 'resolve':
            return self.resolve(data['job_id'], data['confirmed'], data['actor'])
        if type(data['after']) is not int or data['after'] < 0:
            raise ServiceError('invalid_request', 'Invalid worker cursor', 422)
        with self.lock:
            return {'worker_id': self.data['worker_id'], 'events': copy.deepcopy([e for e in self.data['events'] if e['seq'] > data['after']][:20])}


def assert_release(root):
    for path in (root, *root.parents):
        info = path.stat()
        if info.st_uid != 0 or info.st_mode & 0o022:
            raise RuntimeError(f'Root executor requires root-owned release and ancestors without group/world write: {path}')
    for path in root.rglob('*'):
        if path.is_symlink():
            raise RuntimeError(f'Release must not contain symlinks: {path}')
        if path.stat().st_uid != 0 or path.stat().st_mode & 0o022:
            raise RuntimeError(f'Unprotected release file: {path}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state', required=True)
    parser.add_argument('--runs', required=True)
    parser.add_argument('--socket', required=True)
    parser.add_argument('--api-user', default='nhom18-api')
    args = parser.parse_args()
    if sys.platform != 'linux' or os.geteuid() != 0:
        parser.error('Run worker as root inside Ubuntu VM')
    import pwd
    account = pwd.getpwnam(args.api_user)
    assert_release(ROOT)
    provider = os.environ.get('NHOM18_TV3_PROVIDER')
    worker = Worker(ROOT, args.state, args.runs, account.pw_gid, Path(provider) if provider else None)
    socket_path = Path(args.socket)
    socket_path.parent.mkdir(parents=True, mode=0o750, exist_ok=True)
    os.chown(socket_path.parent, 0, account.pw_gid)
    os.chmod(socket_path.parent, 0o750)
    socket_path.unlink(missing_ok=True)  # worker lock already guarantees sole owner

    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            self.connection.settimeout(5)
            try:
                _, uid, _ = __import__('struct').unpack('3i', self.connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
                if uid not in (0, account.pw_uid):
                    raise ServiceError('forbidden', 'RPC peer is not the configured API service', 403)
                raw = self.rfile.readline(262145)
                if len(raw) > 262144 or not raw.endswith(b'\n'):
                    raise ServiceError('invalid_request', 'RPC message too large or incomplete', 422)
                response = {'ok': True, 'data': worker.dispatch(json.loads(raw))}
            except Exception as error:
                response = {'ok': False, 'error': {'code': getattr(error, 'code', 'worker_error'),
                            'message': str(error), 'status': getattr(error, 'status', 503), 'details': getattr(error, 'details', None)}}
            self.wfile.write((dumps(response) + '\n').encode())

    class Server(socketserver.ThreadingUnixStreamServer):
        daemon_threads = True

    with Server(str(socket_path), Handler) as server:
        os.chown(socket_path, 0, account.pw_gid)
        os.chmod(socket_path, 0o660)
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, lambda *_: threading.Thread(target=server.shutdown, daemon=True).start())
        try:
            server.serve_forever(poll_interval=.2)
        finally:
            # Restart recovery owns cleanup of interrupted jobs. Shutdown never stops the topology.
            socket_path.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
