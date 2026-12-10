"""Shared, dependency-free boundary validation and durable JSON primitives."""
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

from workload.config import ConfigError, effective_hash, validate

TERMINAL = {'succeeded', 'failed', 'cancelled'}
ACTIVE = {'queued', 'preparing', 'running', 'cancelling', 'finalizing', 'recovery_required'}
ID = re.compile(r'^[a-f0-9]{32}$')
HASH = re.compile(r'^[a-f0-9]{64}$')
SESSION = re.compile(r'^[a-f0-9]{16}$')


class ServiceError(Exception):
    def __init__(self, code, message, status=409, details=None):
        super().__init__(message)
        self.code, self.status, self.details = code, status, details


def utc():
    return dt.datetime.now(dt.timezone.utc).isoformat().replace('+00:00', 'Z')


def dumps(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def digest(value):
    return hashlib.sha256(dumps(value).encode()).hexdigest()


def atomic_json(path, value, mode=0o600):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix='.' + path.name, dir=path.parent)
    try:
        with os.fdopen(fd, 'w') as stream:
            os.fchmod(stream.fileno(), mode)
            stream.write(dumps(value) + '\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
        parent = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(parent)
        finally:
            os.close(parent)
    finally:
        Path(temp).unlink(missing_ok=True)


def workload_config(cfg):
    try:  # reject NaN/Infinity and lone surrogates anywhere, before they reach a hash or response
        json.dumps(cfg, ensure_ascii=False, allow_nan=False).encode('utf-8')
    except (ValueError, TypeError, RecursionError) as error:
        raise ServiceError('invalid_config', 'Config must contain only finite numbers and valid Unicode text', 422) from error
    problems = validate(cfg)
    if problems:
        raise ServiceError('invalid_config', 'Workload config is invalid', 422, problems)
    # The web boundary accepts only known schema fields. No executable paths or runtime flags.
    allowed = {'schema_version', 'config_id', 'description', 'run_kind', 'protocol', 'network',
               'workload', 'execution'}
    if set(cfg) - allowed:
        raise ServiceError('invalid_config', 'Unknown config fields', 422, sorted(set(cfg) - allowed))
    for section, keys in {
        'network': {'clients', 'servers', 'client_assignment'},
        'workload': {'req_size_bytes', 'resp_size_bytes', 'rate_rps_per_flow', 'concurrency', 'service_delay_ms'},
        'execution': {'warmup_sec', 'duration_sec', 'timeout_ms', 'max_requests_per_flow', 'seed'},
    }.items():
        if set(cfg[section]) != keys:
            raise ServiceError('invalid_config', f'{section} must contain exactly {sorted(keys)}', 422)
    return json.loads(dumps(cfg))


def validate_job(kind, payload):
    if not isinstance(payload, dict):
        raise ServiceError('invalid_request', 'Payload must be an object', 422)
    expected = {'run': {'config', 'config_record_id', 'profile', 'expected_session_id', 'expected_network_config_hash'},
                'start': {'profile', 'actor'},
                'stop': {'expected_session_id', 'expected_network_config_hash', 'actor'},
                'verify': {'expected_session_id', 'expected_network_config_hash', 'actor'},
                'decision': {'expected_session_id', 'expected_network_config_hash', 'actor', 'profile', 'decision', 'confirmed'}}
    if kind not in expected or set(payload) != expected[kind]:
        raise ServiceError('invalid_request', 'Unsupported operation or fields', 422)
    p = json.loads(dumps(payload))
    if 'profile' in p and p['profile'] not in ('A', 'B'):
        raise ServiceError('invalid_request', 'Profile must be A or B', 422)
    for key, pattern in (('expected_session_id', SESSION), ('expected_network_config_hash', HASH), ('config_record_id', ID)):
        if key == 'expected_network_config_hash' and kind == 'stop' and p.get(key) is None:
            continue
        if key in p and (not isinstance(p[key], str) or not pattern.fullmatch(p[key])):
            raise ServiceError('invalid_request', f'Invalid {key}', 422)
    if 'actor' in p and (not isinstance(p['actor'], str) or not 1 <= len(p['actor']) <= 64 or not p['actor'].isprintable()):
        raise ServiceError('invalid_request', 'actor must be a printable declared operator label, 1..64 characters', 422)
    if kind == 'run':
        p['config'] = workload_config(p['config'])
        effective_hash(p['config'])
    if kind == 'decision':
        if p['decision'] not in ('apply', 'ignore') or type(p['confirmed']) is not bool:
            raise ServiceError('invalid_request', 'Invalid decision/confirmed', 422)
        if p['decision'] == 'apply' and p['confirmed'] is not True:
            raise ServiceError('confirmation_required', 'Apply requires explicit confirmed=true', 422)
    return p


def confined_file(base, relative):
    base = Path(base).resolve(strict=True)
    rel = Path(relative)
    if rel.is_absolute() or '..' in rel.parts or not rel.parts:
        raise ServiceError('invalid_artifact', 'Invalid artifact location', 409)
    current = base
    for component in rel.parts:
        current = current / component
        if current.is_symlink():
            raise ServiceError('invalid_artifact', 'Symlinks are not artifacts', 409)
    if not current.is_file() or not current.resolve().is_relative_to(base):
        raise ServiceError('artifact_missing', 'Artifact is missing', 409)
    return current
