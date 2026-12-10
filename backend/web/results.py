"""Read verified artifacts and preserve runner provenance. TV3 algorithms stay external."""
from dataclasses import asdict
import hashlib
import json

from backend.adapters.csv_parser_adapter import parse_csv_file
from backend.web.common import ServiceError, confined_file, dumps, HASH


def artifact_file(base, artifact):
    path = confined_file(base, artifact['relative_path'])
    raw = path.read_bytes()
    if len(raw) != artifact['size_bytes'] or hashlib.sha256(raw).hexdigest() != artifact['sha256']:
        raise ServiceError('artifact_changed', 'Artifact no longer matches immutable manifest', 409)
    return path, raw


def workload_metrics(base, job):
    summary = job.get('result')
    if not summary or not isinstance(summary, dict):
        return {'schema_version': 1, 'data_status': 'pending' if job['state'] in ('queued', 'preparing', 'running', 'cancelling', 'finalizing') else 'unavailable', 'data': None, 'reason': 'runner_result_not_available'}
    if 'windows' not in summary:
        return {'schema_version': 1, 'data_status': 'unavailable', 'data': None, 'reason': 'measurement_metadata_missing'}
    artifacts = job.get('artifacts', [])
    csv = next((a for a in artifacts if a['name'] == 'requests.csv'), None)
    if not csv:
        return {'schema_version': 1, 'data_status': 'unavailable', 'data': None, 'reason': 'requests_csv_missing'}
    path, _ = artifact_file(base, csv)
    windows = summary['windows']
    window = windows.get('expected_window_s') if windows.get('measurement_window_complete') is True else None
    parsed = parse_csv_file(path, data_source=summary['data_source'], window_duration_s=window,
                            measurement_start_ns=windows.get('measurement_start_mono_ns'))
    data = asdict(parsed)
    data.pop('raw_rows', None)
    return {'schema_version': 1, 'data_status': 'ready', 'data_source': summary['data_source'],
            'run_id': job['job_id'], 'config_record_id': job['payload']['config_record_id'],
            'workload_config_hash': summary.get('workload_config_hash'),
            'hash_schema_version': summary.get('hash_schema_version'),
            'network_config_hash': summary.get('network_config_hash'), 'profile': summary.get('profile'),
            'network_session_id': summary.get('network_session_id'), 'windows': windows,
            'load_sustained': summary.get('load_sustained'), 'units': {'latency': 'ms', 'goodput': 'Mbps'},
            'validity': {'measurement_window_complete': windows.get('measurement_window_complete'),
                         'sample_count': parsed.ok_measurement_rows, 'run_succeeded': job['state'] == 'succeeded',
                         'network_condition_verified': False},
            'raw_source': {'artifact_id': csv['artifact_id'], 'sha256': csv['sha256']}, 'data': data}


def verify_provider_sources(root, sources):
    if not isinstance(sources, list) or not sources:
        raise ValueError('raw_source must be a non-empty list of relative_path/sha256 references')
    for source in sources:
        if not isinstance(source, dict) or set(source) != {'relative_path', 'sha256'} or not isinstance(source['sha256'], str) or not HASH.fullmatch(source['sha256']):
            raise ValueError('Invalid provider raw reference')
        try:
            path = confined_file(root, source['relative_path'])
        except (ServiceError, FileNotFoundError, TypeError) as error:
            raise ValueError('Provider raw source is unavailable or outside its directory') from error
        if hashlib.sha256(path.read_bytes()).hexdigest() != source['sha256']:
            raise ValueError('Provider raw source checksum mismatch')


def tv3_data(provider_root, job, kind):
    """Version 1 immutable file provider, installed by TV3/operator outside Git.

    Missing, invalid and stale are different from a successfully measured empty array.
    Provider directory is read-only to the API service in deployment.
    """
    if not provider_root or not provider_root.is_dir():
        return {'schema_version': 1, 'run_id': job['job_id'], 'data_status': 'dependency_unavailable', 'data': None}
    try:
        path = confined_file(provider_root, f'{job["job_id"]}/{kind}.json')
    except (FileNotFoundError, ServiceError) as error:
        missing = {'schema_version': 1, 'run_id': job['job_id'], 'data': None}
        if isinstance(error, ServiceError) and error.code != 'artifact_missing':
            return dict(missing, data_status='invalid', reason=str(error))
        # Once a run ended without publishing, its data never arrives: do not tell the operator to wait.
        if job.get('tv3_error') or job['state'] in ('failed', 'cancelled', 'recovery_required'):
            return dict(missing, data_status='unavailable',
                        reason=job.get('tv3_error') or 'Lượt chạy không hoàn tất nên không có số đo liên kết.')
        return dict(missing, data_status='pending')
    try:
        raw = path.read_bytes()
        data = json.loads(raw)
        dumps(data)  # reject non-finite provider values before constructing an HTTP response
        required = {'schema_version', 'run_id', 'data_source', 'workload_config_hash', 'profile',
                    'network_session_id', 'windows', 'units', 'sample_count', 'validity', 'raw_source', 'data'}
        if not isinstance(data, dict) or not required <= set(data):
            raise ValueError('Required provenance fields missing')
        summary = job.get('result') or {}
        if type(data['schema_version']) is not int or data['schema_version'] != 1 or data['data_source'] != 'real':
            raise ValueError('Unsupported schema or non-real source')
        for key, expected in [('run_id', job['job_id']), ('workload_config_hash', summary.get('workload_config_hash')),
                              ('profile', summary.get('profile')), ('network_session_id', summary.get('network_session_id')),
                              ('windows', summary.get('windows'))]:
            if not expected or data[key] != expected:
                raise ValueError(f'Provenance mismatch: {key}')
        if 'network_config_hash' in data and data['network_config_hash'] != summary.get('network_config_hash'):
            raise ValueError('Provenance mismatch: network_config_hash')
        if type(data['sample_count']) is not int or data['sample_count'] <= 0 or not data['raw_source']:
            raise ValueError('Missing measured samples/raw provenance')
        if not isinstance(data['units'], dict) or not data['units'] or not isinstance(data['validity'], dict) or data['data'] is None:
            raise ValueError('Missing units/validity/data')
        verify_provider_sources(provider_root, data['raw_source'])
        if kind in ('alerts', 'recommendations') and not isinstance(data['data'], list):
            raise ValueError('Expected list')
        return dict(data, data_status='ready', provider_sha256=hashlib.sha256(raw).hexdigest())
    except (ValueError, TypeError, KeyError, OSError) as error:
        return {'schema_version': 1, 'run_id': job['job_id'], 'data_status': 'invalid', 'data': None, 'reason': str(error)}


def comparison(provider_root, a, b):
    if not provider_root:
        raise ServiceError('dependency_unavailable', 'TV3 Compare provider is not configured', 503)
    if a['job_id'] == b['job_id'] or a['state'] != 'succeeded' or b['state'] != 'succeeded':
        raise ServiceError('invalid_pair', 'Select two distinct successful runs')
    sa, sb = a.get('result') or {}, b.get('result') or {}
    if sa.get('profile') != 'A' or sb.get('profile') != 'B' or sa.get('workload_config_hash') != sb.get('workload_config_hash'):
        raise ServiceError('invalid_pair', 'A/B pair must have the same workload hash and ordered profiles A/B')
    for summary in (sa, sb):
        if not isinstance(summary.get('workload_config_hash'), str) or not HASH.fullmatch(summary['workload_config_hash']) or summary.get('hash_schema_version') not in (1, 2) or sa.get('hash_schema_version') != sb.get('hash_schema_version'):
            raise ServiceError('invalid_pair', 'A/B comparison requires known workload hashes using the same supported hash schema')
        if summary.get('data_source') != 'real' or summary.get('load_sustained') is not True or summary.get('windows', {}).get('measurement_window_complete') is not True:
            raise ServiceError('invalid_pair', 'Real, sustained load and complete measurement windows are required')
    try:
        path = confined_file(provider_root, f'{a["job_id"]}--{b["job_id"]}/compare.json')
    except (ServiceError, FileNotFoundError) as error:
        if isinstance(error, ServiceError) and error.code != 'artifact_missing':
            raise
        from measurement.tv3_provider import METHODS, compare_measured
        left, right = (tv3_data(provider_root, job, 'metrics') for job in (a, b))
        if not all(item.get('data_status') == 'ready' and item.get('method') in METHODS for item in (left, right)):
            raise ServiceError('dependency_unavailable', 'TV3 comparison has not been produced for this pair', 503) from error
        try:
            return dict(compare_measured(a, b, left, right), data_status='ready')
        except (ValueError, TypeError, KeyError) as invalid:
            raise ServiceError('invalid_pair', str(invalid), 409) from invalid
    try:
        raw = path.read_bytes()
        result = json.loads(raw)
        dumps(result)
        expected = {j['job_id']: {k: j['result'][k] for k in ('workload_config_hash', 'network_config_hash', 'network_session_id', 'profile', 'windows')}
                    for j in (a, b)}
        if result.get('schema_version') != 1 or result.get('data_source') != 'real' or result.get('input_provenance') != expected:
            raise ValueError('Compare provenance does not match the selected runs')
        if result.get('validity', {}).get('network_condition_equivalent') is not True or not result.get('raw_source') or 'data' not in result:
            raise ValueError('TV3 must verify equivalent measured network conditions and supply raw provenance')
        verify_provider_sources(provider_root, result['raw_source'])
        return dict(result, data_status='ready', provider_sha256=hashlib.sha256(raw).hexdigest())
    except (ValueError, TypeError, KeyError, OSError) as error:
        raise ServiceError('invalid_provider_data', str(error), 409) from error
