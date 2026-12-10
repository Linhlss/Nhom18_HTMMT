"""Publish measured NetLab inputs and compare verified runs."""
from collections import Counter
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile

from backend.adapters.csv_parser_adapter import parse_csv_file
from backend.web.common import atomic_json, digest
from measurement.detect import CONSECUTIVE, LINK_NAMES, METHOD, Requests, assess, server_times
from measurement.link_monitor import link_windows, observed_paths, verified_shaping
from workload.config import offered_load_mbps

# Runs published by an earlier rule carry the same counters, so a pair of them can still be compared.
METHODS = (METHOD, 'nhom18-link-monitor-v2', 'nhom18-link-monitor-v1')


def assess_run(directory, summary):
    """Link windows, alerts and advice of one run, computed only from the raw files in its directory.

    The matrix summary calls this again on the copied files, so published alerts can be reproduced.
    """
    sources = list(directory.glob('run-*/tv3-capture.json'))
    if len(sources) != 1:
        raise ValueError('Expected one runner link capture')
    source = sources[0]
    capture = json.loads(source.read_text())
    before, after = capture['before'], capture['after']
    if capture.get('error') or not before or not after:
        raise ValueError(capture.get('error') or 'Missing testbed condition snapshots')
    if any(before[key] != after[key] for key in ('shaping', 'boot_id', 'apply_size')):
        raise ValueError('Testbed conditions changed during capture')
    rates = verified_shaping(before['shaping'])
    paths = observed_paths(before['flows'], after['flows'], summary['profile'],
                           [f['client_host'] for f in summary['flows']])
    windows = summary['windows']
    if not windows['measurement_window_complete']:
        raise ValueError('The workload did not complete its measurement window')
    rows = link_windows(capture['samples'], windows, rates)
    counts = Counter(row['link_name'] for row in rows if row['value_status'] == 'ok')
    if not counts:
        raise ValueError('No valid post-warm-up link windows to publish')
    coverage = (set(counts) == LINK_NAMES and min(counts.values()) >= CONSECUTIVE
                and sum(counts.values()) == len(rows))
    config_file = directory / 'workload-config.json'
    workload = json.loads(config_file.read_text()) if config_file.exists() else None
    requests = None
    if workload:
        with (directory / 'requests.csv').open(newline='') as stream:
            requests = Requests(list(csv.DictReader(stream)), workload['workload'], paths, server_times(directory))
    alerts, recommendations, peaks = assess(rows, summary['profile'], paths, requests) if coverage else ([], [], {})
    return {'source': source, 'conditions': before, 'workload': workload, 'paths': paths, 'rows': rows, 'sample_count': sum(counts.values()),
            'coverage': coverage, 'alerts': alerts, 'recommendations': recommendations, 'peaks': peaks}


def publish(provider, directory, summary, api_gid):
    """Publish one run and return whether every link was covered, so alerts could be assessed.

    A run whose requests failed under overload is still published: its kernel counters are valid and
    show where the traffic saturated. Compare only accepts succeeded runs with a sustained load.
    """
    run = assess_run(directory, summary)
    workload, windows, coverage, alerts, recommendations = (
        run['workload'], summary['windows'], run['coverage'], run['alerts'], run['recommendations'])
    if summary['load_sustained'] is not True:
        # An empty list would read as "nothing to do" exactly when the network is overloaded.
        for item in recommendations:
            item['load_sustained'] = False
            item['reason'] += (' Lượt này chưa duy trì được tải hoặc có yêu cầu lỗi: '
                               'dùng để chẩn đoán, không dùng làm cặp so sánh A/B.')
    metrics = parse_csv_file(directory / 'requests.csv', data_source='real',
                             window_duration_s=windows['expected_window_s'],
                             measurement_start_ns=windows['measurement_start_mono_ns'])
    application = {'p95_ms': metrics.app_response_p95_ms, 'mean_ms': metrics.app_response_mean_ms,
                   'goodput_s2c_mbps': metrics.goodput.resp_s2c_mbps,
                   'goodput_c2s_mbps': metrics.goodput.req_c2s_mbps,
                   'samples': metrics.ok_measurement_rows,
                   'failed_samples': metrics.measurement_rows - metrics.ok_measurement_rows}
    offered = offered_load_mbps(workload)['server_to_client_mbps'] if workload else None
    run_id = summary['run_id']
    files = [(run['source'], 'kernel-counters.json'), (directory / 'requests.csv', 'requests.csv'), (directory / 'summary.json', 'runner-summary.json')]
    server_logs = [(path, f'server-events-{path.parent.name}.jsonl') for path in sorted(directory.glob('run-*/*/server-events.jsonl'))]
    for alert in alerts:
        # 'signals' and 'dropped_pkts' cover only the windows of the alert; these totals cover the whole run.
        alert['run_totals'] = {'scope': 'whole measurement window', 'offered_s2c_mbps': offered, 'goodput_s2c_mbps': application['goodput_s2c_mbps'],
                               'app_response_mean_ms': application['mean_ms'], 'app_response_p95_ms': application['p95_ms'],
                               'failed_samples': application['failed_samples']}
        alert['raw_reference'] = {'run_id': run_id, 'counters': f'{run_id}/kernel-counters.json', 'requests': f'{run_id}/requests.csv',
                                  'server_logs': [f'{run_id}/{name}' for _, name in server_logs]}
    dest = provider / run_id
    if dest.exists():
        raise FileExistsError(f'TV3 provider output already exists for {run_id}')
    staging = Path(tempfile.mkdtemp(prefix='.tv3-', dir=provider))
    try:
        raw = []
        for file, name in (*files, *server_logs):
            target = staging / name
            shutil.copyfile(file, target)
            raw.append({'relative_path': f'{run_id}/{name}',
                        'sha256': hashlib.sha256(target.read_bytes()).hexdigest()})
        common = {key: summary[key] for key in ('run_id', 'workload_config_hash', 'profile', 'network_session_id',
                                                'network_config_hash', 'windows')}
        common.update(schema_version=1, data_source='real', method=METHOD, sample_count=run['sample_count'],
                      units={'throughput': 'Mbps', 'utilization': '%', 'latency': 'ms', 'window': 's', 'drops': 'packets'},
                      validity={'shaping_verified': True, 'paths_verified': True, 'complete_link_coverage': coverage,
                                'all_requests_ok': summary['status'] == 'OK', 'load_sustained': summary['load_sustained']},
                      raw_source=raw)
        atomic_json(staging / 'metrics.json', dict(common, data={
            'link_metrics': run['rows'], 'paths': run['paths'], 'link_peak_util_pct': run['peaks'],
            'boot_id': run['conditions']['boot_id'], 'shaping_hash': digest(run['conditions']['shaping']),
            'application': application,
        }))
        if coverage:
            atomic_json(staging / 'alerts.json', dict(common, data=alerts))
            atomic_json(staging / 'recommendations.json', dict(common, data=recommendations))
        for path in staging.iterdir():
            if api_gid is not None:
                os.chown(path, -1, api_gid)
            path.chmod(0o640)
        if api_gid is not None:
            os.chown(staging, -1, api_gid)
        staging.chmod(0o750)
        staging.rename(dest)
        return coverage
    finally:
        if staging.exists():
            shutil.rmtree(staging)


def flow_rates(summary):
    return {(f['flow_id'], f['client_host'], f['server_host']): f['actual_rate_rps'] for f in summary['flows']}


def compare_measured(job_a, job_b, measured_a, measured_b):
    """Treat a pilot as one paired measurement, with no estimate of repeat variability."""
    a, b = measured_a['data'], measured_b['data']
    if (not all(item['validity']['complete_link_coverage'] and item['validity']['shaping_verified']
                and item['validity']['paths_verified'] for item in (measured_a, measured_b))
            or measured_a['method'] != measured_b['method'] or measured_a['method'] not in METHODS
            or any(a[key] != b[key] for key in ('boot_id', 'shaping_hash'))
            or measured_a['network_session_id'] != measured_b['network_session_id']
            or job_a['payload']['config_record_id'] != job_b['payload']['config_record_id']
            or a['application']['samples'] != b['application']['samples']):
        raise ValueError('Compare requires matched VM, testbed, HTB, configuration, measured samples and verified link/path data')
    left, right = flow_rates(job_a['result']), flow_rates(job_b['result'])
    if (not left or left.keys() != right.keys() or
            any(not left[k] or not right[k] or abs(left[k] - right[k]) / left[k] > .1 for k in left)):
        raise ValueError('Per-flow measured offered rates or endpoints do not match')
    result = {}
    for key in ('p95_ms', 'mean_ms', 'goodput_s2c_mbps', 'goodput_c2s_mbps'):
        va, vb = a['application'][key], b['application'][key]
        if va is None or vb is None:
            raise ValueError(f'Missing application metric: {key}')
        result[key] = {'A': va, 'B': vb, 'delta': vb - va,
                       'delta_pct': (vb - va) * 100 / va if va else None}
    return {
        'schema_version': 1, 'data_source': 'real', 'method': measured_a['method'],
        'input_provenance': {job['job_id']: {k: job['result'][k] for k in ('workload_config_hash', 'network_config_hash',
                           'network_session_id', 'profile', 'windows')} for job in (job_a, job_b)},
        'validity': {'network_condition_equivalent': True, 'pair_count': 1},
        'raw_source': measured_a['raw_source'] + measured_b['raw_source'],
        'data': {'application': result, 'paths': {p: r['paths'] for p, r in (('A', a), ('B', b))},
                 'peak_util_pct': {p: r['link_peak_util_pct'] for p, r in (('A', a), ('B', b))}},
    }
